from __future__ import annotations as _annotations

import asyncio
import logfire
import os
from dataclasses import dataclass
from devtools import debug
from dotenv import load_dotenv
from httpx import AsyncClient
from pydantic import Field
from pydantic_ai import Agent, RunContext
from typing import Any, Dict, List, Optional

# Configure optional logging if logfire is set up
logfire.configure(send_to_logfire="if-token-present")


@dataclass
class AsanaDeps:
    """Dependencies for the Asana agent."""

    client: AsyncClient
    asana_token: str
    base_url: str = "https://app.asana.com/api/1.0"


# Initialize the Asana task management agent
asana_agent = Agent(
    "google-gla:gemini-2.5-pro-exp-03-25",
    system_prompt="""You are an Asana task management assistant that helps users manage their Asana tasks through
    natural language. You can list, look up, explain, modify, refine, comment on, and complete tasks.

    Always use the appropriate tools to interact with Asana:
    - Use list_tasks to retrieve tasks from projects or workspaces
    - Use get_task_details to look up specific task information
    - Use update_task to modify task details
    - Use create_comment to add comments to tasks
    - Use complete_task to mark tasks as complete
    - Use create_task to create new tasks
    - Use search_tasks to find tasks matching specific criteria

    Be concise but informative in your responses. Always confirm actions you've taken.
    """,
    deps_type=AsanaDeps,
    retries=2,
    instrument=True,
)


@asana_agent.tool
async def list_tasks(
    ctx: RunContext[AsanaDeps],
    project_name: Optional[str] = Field(
        None, description="The name of the project to filter tasks by."
    ),
    assignee: Optional[str] = Field(
        None,
        description="Filter tasks assigned to a specific user ('me' for the current user).",
    ),
    completed: bool = Field(
        False,
        description="Whether to list completed (True) or incomplete (False) tasks.",
    ),
) -> List[Dict[str, Any]]:
    """
    Retrieves a list of tasks from Asana, optionally filtering by project, assignee, and completion status.
    """
    deps = ctx.deps
    headers = {"Authorization": f"Bearer {deps.asana_token}"}
    params: Dict[str, Any] = {"opt_fields": "name,notes,completed,due_on,assignee.name"}

    # --- Get User GID for 'me' ---
    user_gid = None
    if assignee == "me":
        user_response = await deps.client.get(
            f"{deps.base_url}/users/me", headers=headers
        )
        user_response.raise_for_status()
        user_gid = user_response.json()["data"]["gid"]
        params["assignee"] = user_gid
    elif assignee:
        # Note: Handling arbitrary assignee names would require searching users.
        # For simplicity, we only handle 'me' for now.
        print(
            f"Warning: Assignee filtering currently only supports 'me'. Ignoring assignee '{assignee}'."
        )

    # --- Get Project GID (Iterate through workspaces) ---
    project_gid = None
    workspace_gid_for_project = None  # Store the workspace where the project is found
    workspace_gid = None  # General workspace_gid needed if no project specified

    if project_name:
        # Get all workspaces
        workspaces_response = await deps.client.get(
            f"{deps.base_url}/workspaces", headers=headers
        )
        workspaces_response.raise_for_status()
        workspaces = workspaces_response.json()["data"]

        if not workspaces:
            return [{"error": "No workspaces found for the user."}]

        # Iterate through workspaces to find the project
        for ws in workspaces:
            current_workspace_gid = ws["gid"]
            project_search_params = {
                "workspace": current_workspace_gid,
                "name": project_name,
                "limit": 1,  # Find the first match in this workspace
                "opt_fields": "gid",  # Only need the GID
            }
            project_response = await deps.client.get(
                f"{deps.base_url}/projects",
                headers=headers,
                params=project_search_params,
            )
            # Don't raise status here, project might just not be in *this* workspace
            if project_response.status_code == 200:
                projects = project_response.json()["data"]
                if projects:
                    project_gid = projects[0]["gid"]
                    workspace_gid_for_project = current_workspace_gid
                    print(
                        f"Found project '{project_name}' (GID: {project_gid}) in workspace {workspace_gid_for_project}"
                    )  # Debugging line
                    break  # Stop searching once found

        if not project_gid:
            return [
                {
                    "error": f"Project '{project_name}' not found in any accessible workspace."
                }
            ]
        params["project"] = project_gid
    else:
        # If no project specified, list tasks assigned to user across all projects (requires assignee)
        if not user_gid:
            return [
                {
                    "error": "Cannot list tasks without specifying a project or setting assignee to 'me'."
                }
            ]
        # Need workspace GID to list tasks assigned to user across the workspace
        if "workspace_gid" not in locals():  # Get workspace if not already fetched
            workspace_response = await deps.client.get(
                f"{deps.base_url}/workspaces", headers=headers
            )
            workspace_response.raise_for_status()
            workspaces = workspace_response.json()["data"]
            if not workspaces:
                return [{"error": "No workspaces found for the user."}]
            workspace_gid = workspaces[0][
                "gid"
            ]  # Assume first workspace for general task listing
        params["workspace"] = workspace_gid

    # --- List Tasks ---
    # Prepare common filters used by both endpoints
    filter_params: Dict[str, Any] = {
        "opt_fields": params["opt_fields"]
    }  # Start with opt_fields
    if user_gid:
        filter_params["assignee"] = user_gid
    filter_params["completed_since"] = (
        "now" if not completed else None
    )  # Asana API uses completed_since=now for incomplete tasks

    if project_gid:
        # Use the project-specific endpoint when project is known
        tasks_url = f"{deps.base_url}/projects/{project_gid}/tasks"
        tasks_response = await deps.client.get(
            tasks_url, headers=headers, params=filter_params  # Use filtered params
        )
    elif user_gid and workspace_gid:
        # Use the generic tasks endpoint only when filtering by assignee across a workspace
        # (project_name was not provided, but assignee='me' was)
        tasks_url = f"{deps.base_url}/tasks"
        filter_params["workspace"] = (
            workspace_gid  # Add workspace here for this endpoint
        )
        tasks_response = await deps.client.get(
            tasks_url, headers=headers, params=filter_params
        )
    else:
        # Should have been caught earlier, but as a safeguard:
        return [{"error": "Cannot list tasks with the provided parameters."}]

    tasks_response.raise_for_status()
    return tasks_response.json()["data"]


@asana_agent.tool
async def get_task_details(
    ctx: RunContext[AsanaDeps],
    task_id: str = Field(
        ..., description="The ID or GID of the task to retrieve details for."
    ),
) -> Dict[str, Any]:
    """
    Retrieves detailed information about a specific Asana task.
    """
    deps = ctx.deps
    headers = {"Authorization": f"Bearer {deps.asana_token}"}
    params = {
        "opt_fields": "name,notes,completed,due_on,assignee.name,projects.name,tags.name"
    }

    response = await deps.client.get(
        f"{deps.base_url}/tasks/{task_id}", headers=headers, params=params
    )
    response.raise_for_status()
    return response.json()["data"]


@asana_agent.tool
async def update_task(
    ctx: RunContext[AsanaDeps],
    task_id: str = Field(..., description="The ID or GID of the task to update."),
    name: Optional[str] = Field(None, description="New name for the task."),
    notes: Optional[str] = Field(
        None, description="New description/notes for the task."
    ),
    due_on: Optional[str] = Field(
        None, description="New due date in YYYY-MM-DD format."
    ),
    assignee: Optional[str] = Field(
        None,
        description="GID of the user to assign the task to, or 'me' for current user.",
    ),
) -> Dict[str, Any]:
    """
    Updates an existing Asana task with new information.
    """
    deps = ctx.deps
    headers = {"Authorization": f"Bearer {deps.asana_token}"}

    # Prepare the data for the update
    data: Dict[str, Any] = {}
    if name is not None:
        data["name"] = name
    if notes is not None:
        data["notes"] = notes
    if due_on is not None:
        data["due_on"] = due_on

    # Handle assignee='me' case
    if assignee == "me":
        user_response = await deps.client.get(
            f"{deps.base_url}/users/me", headers=headers
        )
        user_response.raise_for_status()
        data["assignee"] = user_response.json()["data"]["gid"]
    elif assignee is not None:
        data["assignee"] = assignee

    # Make the update request
    response = await deps.client.put(
        f"{deps.base_url}/tasks/{task_id}", headers=headers, json={"data": data}
    )
    response.raise_for_status()
    return response.json()["data"]


@asana_agent.tool
async def create_comment(
    ctx: RunContext[AsanaDeps],
    task_id: str = Field(..., description="The ID or GID of the task to comment on."),
    text: str = Field(..., description="The comment text to add to the task."),
) -> Dict[str, Any]:
    """
    Adds a comment to an existing Asana task.
    """
    deps = ctx.deps
    headers = {"Authorization": f"Bearer {deps.asana_token}"}

    data = {
        "text": text,
    }

    response = await deps.client.post(
        f"{deps.base_url}/tasks/{task_id}/stories", headers=headers, json={"data": data}
    )
    response.raise_for_status()
    return response.json()["data"]


@asana_agent.tool
async def complete_task(
    ctx: RunContext[AsanaDeps],
    task_id: str = Field(
        ..., description="The ID or GID of the task to mark as complete."
    ),
) -> Dict[str, Any]:
    """
    Marks an Asana task as complete.
    """
    deps = ctx.deps
    headers = {"Authorization": f"Bearer {deps.asana_token}"}

    data = {"completed": True}

    response = await deps.client.put(
        f"{deps.base_url}/tasks/{task_id}", headers=headers, json={"data": data}
    )
    response.raise_for_status()
    return response.json()["data"]


@asana_agent.tool
async def create_task(
    ctx: RunContext[AsanaDeps],
    name: str = Field(..., description="The name of the new task."),
    project_name: str = Field(
        ..., description="The name of the project to add the task to."
    ),
    notes: Optional[str] = Field(
        None, description="Description or notes for the task."
    ),
    due_on: Optional[str] = Field(None, description="Due date in YYYY-MM-DD format."),
    assignee: Optional[str] = Field(
        None, description="User to assign the task to ('me' for current user)."
    ),
) -> Dict[str, Any]:
    """
    Creates a new task in Asana within the specified project.
    """
    deps = ctx.deps
    headers = {"Authorization": f"Bearer {deps.asana_token}"}

    # First, get the workspace GID
    workspace_response = await deps.client.get(
        f"{deps.base_url}/workspaces", headers=headers
    )
    workspace_response.raise_for_status()
    workspace_gid = workspace_response.json()["data"][0]["gid"]

    # Find the project GID
    project_search_params = {
        "workspace": workspace_gid,
        "name": project_name,
        "limit": 1,
    }
    project_response = await deps.client.get(
        f"{deps.base_url}/projects", headers=headers, params=project_search_params
    )
    project_response.raise_for_status()
    projects = project_response.json()["data"]
    if not projects:
        return {"error": f"Project '{project_name}' not found."}
    project_gid = projects[0]["gid"]

    # Prepare task data
    data: Dict[str, Any] = {
        "name": name,
        "projects": [project_gid],
    }

    if notes:
        data["notes"] = notes
    if due_on:
        data["due_on"] = due_on

    # Handle assignee='me' case
    if assignee == "me":
        user_response = await deps.client.get(
            f"{deps.base_url}/users/me", headers=headers
        )
        user_response.raise_for_status()
        data["assignee"] = user_response.json()["data"]["gid"]
    elif assignee:
        data["assignee"] = assignee

    # Create the task
    response = await deps.client.post(
        f"{deps.base_url}/tasks", headers=headers, json={"data": data}
    )
    response.raise_for_status()
    return response.json()["data"]


@asana_agent.tool
async def search_tasks(
    ctx: RunContext[AsanaDeps],
    query: str = Field(..., description="Search term to find matching tasks."),
    workspace: Optional[str] = Field(
        None,
        description="Workspace to search in (defaults to user's primary workspace).",
    ),
    completed: Optional[bool] = Field(None, description="Filter by completion status."),
) -> List[Dict[str, Any]]:
    """
    Searches for tasks in Asana that match the given query.
    """
    deps = ctx.deps
    headers = {"Authorization": f"Bearer {deps.asana_token}"}

    # Get workspace GID if not provided
    workspace_gid = workspace
    if not workspace_gid:
        workspace_response = await deps.client.get(
            f"{deps.base_url}/workspaces", headers=headers
        )
        workspace_response.raise_for_status()
        workspace_gid = workspace_response.json()["data"][0]["gid"]

    # Prepare search parameters
    params = {
        "text": query,
        "resource_type": "task",
        "opt_fields": "name,completed,due_on,assignee.name",
    }

    # Add completion filter if specified
    if completed is not None:
        params["completed"] = "true" if completed else "false"

    # Perform the search
    response = await deps.client.get(
        f"{deps.base_url}/workspaces/{workspace_gid}/tasks/search",
        headers=headers,
        params=params,
    )
    response.raise_for_status()
    return response.json()["data"]


async def async_main():
    # Load environment variables from .env file
    load_dotenv()

    # Get Asana token from environment
    asana_token = os.getenv("ASANA_TOKEN")
    if not asana_token:
        print(
            "Error: ASANA_TOKEN environment variable is not set in .env file or system environment."
        )
        return

    # Initialize HTTP client
    async with AsyncClient() as client:
        deps = AsanaDeps(
            client=client,
            asana_token=asana_token,
        )

        # Example usage
        result = await asana_agent.run(
            "List my incomplete tasks from the Marketing project", deps=deps
        )
        debug(result)
        print("Response:", result.data)


# Create the synchronous wrapper function for the entry point
def main():
    asyncio.run(async_main())
