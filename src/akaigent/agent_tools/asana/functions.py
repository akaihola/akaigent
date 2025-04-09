from __future__ import annotations

import time
from typing import Any

from logfire import log, span
from pydantic_ai import ModelRetry, RunContext

from akaigent.agent_dependencies import Deps


async def sync_all_asana_tasks(ctx: RunContext[Deps]) -> str:
    """Synchronize all Asana tasks to the local RAG system.

    This performs a full synchronization of all tasks from all workspaces and projects
    to ensure the local RAG system is up to date.
    """
    with span("Syncing all Asana tasks"):
        # Get all workspaces
        workspaces = await ctx.deps.asana_client.get_workspaces()

        total_tasks = 0
        for workspace in workspaces:
            workspace_gid = workspace["gid"]
            workspace_name = workspace["name"]

            log("info", f"Syncing workspace: {workspace_name}")

            # Get all projects in the workspace
            projects = await ctx.deps.asana_client.get_projects(workspace_gid)

            # Get tasks directly in the workspace (not in any project)
            try:
                workspace_tasks = await ctx.deps.asana_client.get_tasks(
                    workspace_gid=workspace_gid,
                )
            except Exception as e:
                print(
                    f"[sync_all_asana_tasks] RetryError or API error fetching workspace tasks with workspace_gid={workspace_gid}",
                )
                if hasattr(e, "last_attempt"):
                    last_exc = e.last_attempt.exception()
                    print(f"Last exception: {last_exc!r}")
                    if last_exc.__class__.__name__ == "ApiException":
                        for attr in ["status", "reason", "body", "headers"]:
                            val = getattr(last_exc, attr, None)
                            if val:
                                print(f"ApiException {attr}: {val}")
                    response = getattr(last_exc, "response", None)
                else:
                    print(f"Exception: {e!r}")
                    if e.__class__.__name__ == "ApiException":
                        for attr in ["status", "reason", "body", "headers"]:
                            val = getattr(e, attr, None)
                            if val:
                                print(f"ApiException {attr}: {val}")
                    response = getattr(e, "response", None)
                if response is not None:
                    try:
                        content = getattr(response, "text", None) or getattr(
                            response,
                            "content",
                            None,
                        )
                        if content:
                            print(f"Error response content: {content}")
                    except Exception as resp_ex:
                        print(f"Could not read error response content: {resp_ex}")
                raise
            log("info", f"Found {len(workspace_tasks)} tasks directly in workspace")

            # Add workspace tasks to RAG
            for task in workspace_tasks:
                await ctx.deps.rag_system.add_task(task)
                total_tasks += 1

            # Process each project
            for project in projects:
                project_gid = project["gid"]
                project_name = project["name"]

                log("info", f"Syncing project: {project_name}")

                # Get all tasks in the project
                try:
                    project_tasks = await ctx.deps.asana_client.get_tasks(
                        project_gid=project_gid,
                    )
                except Exception as e:
                    print(
                        f"[sync_all_asana_tasks] RetryError or API error fetching project tasks with project_gid={project_gid}",
                    )
                    if hasattr(e, "last_attempt"):
                        last_exc = e.last_attempt.exception()
                        print(f"Last exception: {last_exc!r}")
                        if last_exc.__class__.__name__ == "ApiException":
                            for attr in ["status", "reason", "body", "headers"]:
                                val = getattr(last_exc, attr, None)
                                if val:
                                    print(f"ApiException {attr}: {val}")
                        response = getattr(last_exc, "response", None)
                    else:
                        print(f"Exception: {e!r}")
                        if e.__class__.__name__ == "ApiException":
                            for attr in ["status", "reason", "body", "headers"]:
                                val = getattr(e, attr, None)
                                if val:
                                    print(f"ApiException {attr}: {val}")
                        response = getattr(e, "response", None)
                    if response is not None:
                        try:
                            content = getattr(response, "text", None) or getattr(
                                response,
                                "content",
                                None,
                            )
                            if content:
                                print(f"Error response content: {content}")
                        except Exception as resp_ex:
                            print(f"Could not read error response content: {resp_ex}")
                    raise
                log("info", f"Found {len(project_tasks)} tasks in project")

                # Add project tasks to RAG
                for task in project_tasks:
                    await ctx.deps.rag_system.add_task(task)
                    total_tasks += 1

                # Get sections in the project
                sections = await ctx.deps.asana_client.get_sections(project_gid)

                # Process each section
                for section in sections:
                    section_gid = section["gid"]
                    section_name = section["name"]

                    log("info", f"Syncing section: {section_name}")

                    # Get tasks in the section
                    try:
                        section_tasks = await ctx.deps.asana_client.get_tasks(
                            section_gid=section_gid,
                        )
                    except Exception as e:
                        print(
                            f"[sync_all_asana_tasks] RetryError or API error fetching section tasks with section_gid={section_gid}",
                        )
                        if hasattr(e, "last_attempt"):
                            last_exc = e.last_attempt.exception()
                            print(f"Last exception: {last_exc!r}")
                            if last_exc.__class__.__name__ == "ApiException":
                                for attr in ["status", "reason", "body", "headers"]:
                                    val = getattr(last_exc, attr, None)
                                    if val:
                                        print(f"ApiException {attr}: {val}")
                            response = getattr(last_exc, "response", None)
                        else:
                            print(f"Exception: {e!r}")
                            if e.__class__.__name__ == "ApiException":
                                for attr in ["status", "reason", "body", "headers"]:
                                    val = getattr(e, attr, None)
                                    if val:
                                        print(f"ApiException {attr}: {val}")
                            response = getattr(e, "response", None)
                        if response is not None:
                            try:
                                content = getattr(response, "text", None) or getattr(
                                    response,
                                    "content",
                                    None,
                                )
                                if content:
                                    print(f"Error response content: {content}")
                            except Exception as resp_ex:
                                print(
                                    f"Could not read error response content: {resp_ex}",
                                )
                        raise
                    log("info", f"Found {len(section_tasks)} tasks in section")

                    # Add section tasks to RAG
                    for task in section_tasks:
                        await ctx.deps.rag_system.add_task(task)
                        total_tasks += 1

        return (
            f"Successfully synchronized {total_tasks} tasks from Asana"
            " to the local RAG system."
        )


async def get_tasks_from_rag(
    ctx: RunContext[Deps],
    query: str,
    completed: bool | None = None,
    workspace_id: str | None = None,
    project_id: str | None = None,
    limit: int | None = 10,
) -> list[dict[str, Any]]:
    """Search for tasks in the local RAG system using natural language.

    Args:
        ctx: The run context
        query: Natural language query to search for
        completed: Filter by completion status (True/False)
        workspace_id: Filter by workspace ID
        project_id: Filter by project ID
        limit: Maximum number of results to return (default: 10)

    Returns:
        List of matching tasks with relevance scores

    """
    # Ensure RAG is initialized
    if not ctx.deps.rag_system.collection:
        await ctx.deps.rag_system.initialize()

    # Build filters
    filters = {}
    if completed is not None:
        filters["completed"] = completed
    if workspace_id:
        filters["workspace_id"] = workspace_id
    if project_id:
        filters["project_ids"] = project_id

    # Execute search
    with span("Searching RAG", query=query, filters=filters):
        results = await ctx.deps.rag_system.search(
            query=query,
            filters=filters,
            limit=limit or 10,
        )

        # Format results for better readability
        formatted_results = []
        for result in results:
            task_metadata = result["metadata"]

            formatted_task = {
                "id": result["task_id"],
                "name": task_metadata.get("task_name", ""),
                "completed": task_metadata.get("completed", False),
                "due_on": task_metadata.get("due_on", ""),
                "workspace": {
                    "id": task_metadata.get("workspace_id", ""),
                    "name": task_metadata.get("workspace_name", ""),
                },
                "relevance_score": (
                    round(result.get("relevance", 0) * 100) / 100
                    if result.get("relevance")
                    else None
                ),
            }

            # Add projects if available
            if task_metadata.get("project_names") and task_metadata.get("project_ids"):
                project_names = task_metadata.get("project_names", "").split(",")
                project_ids = task_metadata.get("project_ids", "").split(",")

                formatted_task["projects"] = [
                    {"id": pid, "name": pname}
                    for pid, pname in zip(project_ids, project_names, strict=False)
                    if pid and pname
                ]

            formatted_results.append(formatted_task)

        return formatted_results


async def list_asana_workspaces(ctx: RunContext[Deps]) -> list[dict[str, str]]:
    """List all Asana workspaces the user has access to.

    This tool allows viewing all available workspaces.
    """
    workspaces = await ctx.deps.asana_client.get_workspaces()
    return [{"id": w["gid"], "name": w["name"]} for w in workspaces]


async def list_asana_projects(
    ctx: RunContext[Deps],
    workspace_id: str,
) -> list[dict[str, str]]:
    """List all projects in a specific Asana workspace.

    Args:
        ctx: The run context
        workspace_id: The ID of the workspace to list projects from

    Returns:
        List of projects with ID and name

    """
    projects = await ctx.deps.asana_client.get_projects(workspace_id)
    return [{"id": p["gid"], "name": p["name"]} for p in projects]


async def get_asana_task(ctx: RunContext[Deps], task_id: str) -> dict[str, Any]:
    """Get details of a specific Asana task by ID.

    This will fetch the task from Asana and also update the local RAG system.

    Args:
        ctx: The run context
        task_id: The ID of the task to retrieve

    Returns:
        Task details

    """
    # First, update the RAG
    await sync_recent_changes(ctx)

    # Get the task from Asana
    task = await ctx.deps.asana_client.get_task(task_id)

    # Update the RAG with the latest task data
    await ctx.deps.rag_system.add_task(task)

    # Format the response for better readability
    formatted_task = {
        "id": task["gid"],
        "name": task.get("name", ""),
        "description": task.get("notes", ""),
        "completed": task.get("completed", False),
        "due_on": task.get("due_on", ""),
        "created_at": task.get("created_at", ""),
        "modified_at": task.get("modified_at", ""),
    }

    # Add workspace information
    if task.get("workspace"):
        formatted_task["workspace"] = {
            "id": task["workspace"]["gid"],
            "name": task["workspace"].get("name", ""),
        }

    # Add project information
    if task.get("projects"):
        formatted_task["projects"] = [
            {"id": p["gid"], "name": p["name"]} for p in task["projects"]
        ]

    # Add assignee information
    if task.get("assignee"):
        formatted_task["assignee"] = {
            "id": task["assignee"]["gid"],
            "name": task["assignee"].get("name", ""),
        }

    return formatted_task


async def update_asana_task(
    ctx: RunContext[Deps],
    task_id: str,
    name: str | None = None,
    notes: str | None = None,
    completed: bool | None = None,
    due_on: str | None = None,
) -> dict[str, Any]:
    """Update an existing Asana task.

    This will update the task in Asana and also in the local RAG system.

    Args:
        ctx: The run context
        task_id: The ID of the task to update
        name: New name for the task
        notes: New description for the task
        completed: New completion status
        due_on: New due date (format: YYYY-MM-DD)

    Returns:
        Updated task details

    """
    # First, update the RAG
    await sync_recent_changes(ctx)

    # Prepare update data
    update_data = {}
    if name is not None:
        update_data["name"] = name
    if notes is not None:
        update_data["notes"] = notes
    if completed is not None:
        update_data["completed"] = completed
    if due_on is not None:
        update_data["due_on"] = due_on

    if not update_data:
        raise ModelRetry("No update data provided.")

    # Update the task
    updated_task = await ctx.deps.asana_client.update_task(task_id, update_data)

    # Update the task in RAG
    await ctx.deps.rag_system.add_task(updated_task)

    # Format the response
    return {
        "id": updated_task["gid"],
        "name": updated_task["name"],
        "description": updated_task.get("notes", ""),
        "completed": updated_task.get("completed", False),
        "due_on": updated_task.get("due_on", ""),
        "updated_at": updated_task.get("modified_at", ""),
    }


async def create_asana_task(
    ctx: RunContext[Deps],
    name: str,
    workspace_id: str,
    notes: str | None = None,
    project_id: str | None = None,
    due_on: str | None = None,
) -> dict[str, Any]:
    """Create a new Asana task.

    This will create a task in Asana and also add it to the local RAG system.

    Args:
        ctx: The run context
        name: Name of the task
        workspace_id: ID of the workspace to create the task in
        notes: Description of the task
        project_id: ID of the project to add the task to (optional)
        due_on: Due date in YYYY-MM-DD format (optional)

    Returns:
        Created task details

    """
    # First, update the RAG
    await sync_recent_changes(ctx)

    # Prepare task data
    task_data = {
        "name": name,
        "workspace": workspace_id,
    }

    if notes:
        task_data["notes"] = notes
    if due_on:
        task_data["due_on"] = due_on
    if project_id:
        task_data["projects"] = [project_id]

    # Create the task
    created_task = await ctx.deps.asana_client.create_task(task_data)

    # Add the task to RAG
    await ctx.deps.rag_system.add_task(created_task)

    # Format the response
    return {
        "id": created_task["gid"],
        "name": created_task["name"],
        "description": created_task.get("notes", ""),
        "completed": created_task.get("completed", False),
        "due_on": created_task.get("due_on", ""),
        "created_at": created_task.get("created_at", ""),
    }


async def sync_recent_changes(ctx: RunContext[Deps]) -> None:
    """Sync recent changes from Asana to the local RAG system.

    This is a more efficient version that only syncs tasks that have been
    modified recently rather than doing a full sync.
    """
    # Get the last 24 hours of updated tasks
    yesterday = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400))

    with span("Syncing recent task changes"):
        workspaces = await ctx.deps.asana_client.get_workspaces()

        for workspace in workspaces:
            workspace_gid = workspace["gid"]

            # Fetch users in the workspace
            users = await ctx.deps.asana_client.get_users(workspace_gid)

            for user in users:
                user_gid = user.get("gid")
                user_name = user.get("name", "")
                print(
                    f"Fetching recently modified tasks for user '{user_name}' ({user_gid}) in workspace {workspace_gid}",
                )

                try:
                    recent_tasks = await ctx.deps.asana_client.get_tasks(
                        workspace_gid=workspace_gid,
                        assignee=user_gid,
                        modified_since=yesterday,
                    )
                except Exception as e:
                    print(
                        f"[sync_recent_changes] RetryError or API error fetching recent tasks for user {user_name} ({user_gid}) in workspace {workspace_gid}",
                    )
                    if hasattr(e, "last_attempt"):
                        last_exc = e.last_attempt.exception()
                        print(f"Last exception: {last_exc!r}")
                        if last_exc.__class__.__name__ == "ApiException":
                            for attr in ["status", "reason", "body", "headers"]:
                                val = getattr(last_exc, attr, None)
                                if val:
                                    print(f"ApiException {attr}: {val}")
                        response = getattr(last_exc, "response", None)
                    else:
                        print(f"Exception: {e!r}")
                        if e.__class__.__name__ == "ApiException":
                            for attr in ["status", "reason", "body", "headers"]:
                                val = getattr(e, attr, None)
                                if val:
                                    print(f"ApiException {attr}: {val}")
                        response = getattr(e, "response", None)
                    if response is not None:
                        try:
                            content = getattr(response, "text", None) or getattr(
                                response,
                                "content",
                                None,
                            )
                            if content:
                                print(f"Error response content: {content}")
                        except Exception as resp_ex:
                            print(f"Could not read error response content: {resp_ex}")
                    continue

                log(
                    "info",
                    f"Found {len(recent_tasks)} recently modified tasks for user '{user_name}'",
                )

                # Update the RAG with recent tasks
                for task in recent_tasks:
                    await ctx.deps.rag_system.add_task(task)
