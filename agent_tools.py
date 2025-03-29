from __future__ import annotations as _annotations

from typing import Any, Dict, List, Optional
import logfire
from pydantic_ai import RunContext, ModelRetry

from agent import AsanaDeps


async def _make_asana_request(
    ctx: RunContext[AsanaDeps],
    method: str,
    endpoint: str,
    params: Optional[Dict[str, Any]] = None,
    json_data: Optional[Dict[str, Any]] = None,
) -> Any:
    """Helper function to make authenticated Asana API requests.

    Args:
        ctx: The run context with dependencies.
        method: HTTP method (get, post, put, delete).
        endpoint: Asana API endpoint.
        params: Query parameters.
        json_data: JSON data for POST/PUT requests.

    Returns:
        Parsed JSON response.
    """
    url = f"{ctx.deps.base_url}/{endpoint}"
    headers = {
        "Authorization": f"Bearer {ctx.deps.asana_token}",
        "Accept": "application/json",
    }

    with logfire.span(
        f"calling Asana API: {method} {endpoint}", params=params, json_data=json_data
    ) as span:
        response = None
        if method.lower() == "get":
            response = await ctx.deps.client.get(url, headers=headers, params=params)
        elif method.lower() == "post":
            response = await ctx.deps.client.post(
                url, headers=headers, params=params, json=json_data
            )
        elif method.lower() == "put":
            response = await ctx.deps.client.put(
                url, headers=headers, params=params, json=json_data
            )
        elif method.lower() == "delete":
            response = await ctx.deps.client.delete(url, headers=headers, params=params)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        try:
            response.raise_for_status()
            data = response.json()
            span.set_attribute("response", data)
            return data
        except Exception as e:
            span.set_attribute("error", str(e))
            span.set_attribute(
                "status_code", response.status_code if response else "Unknown"
            )
            if response and 400 <= response.status_code < 500:
                error_msg = f"Asana API error: {response.text}"
                raise ModelRetry(error_msg)
            raise


@asana_agent.tool
async def get_user_info(ctx: RunContext[AsanaDeps]) -> Dict[str, Any]:
    """Get information about the current user.

    Args:
        ctx: The run context with dependencies.

    Returns:
        User information including workspaces and ID.
    """
    response = await _make_asana_request(ctx, "get", "users/me")
    return response.get("data", {})


@asana_agent.tool
async def list_workspaces(ctx: RunContext[AsanaDeps]) -> List[Dict[str, Any]]:
    """List all workspaces available to the user.

    Args:
        ctx: The run context with dependencies.

    Returns:
        List of workspaces with their IDs and names.
    """
    response = await _make_asana_request(ctx, "get", "workspaces")
    return response.get("data", [])


@asana_agent.tool
async def list_projects(
    ctx: RunContext[AsanaDeps], workspace_gid: str
) -> List[Dict[str, Any]]:
    """List all projects in a workspace.

    Args:
        ctx: The run context with dependencies.
        workspace_gid: The GID of the workspace to list projects from.

    Returns:
        List of projects with their IDs and names.
    """
    params = {"workspace": workspace_gid}
    response = await _make_asana_request(ctx, "get", "projects", params=params)
    return response.get("data", [])


@asana_agent.tool
async def list_tasks(
    ctx: RunContext[AsanaDeps],
    project_gid: Optional[str] = None,
    workspace_gid: Optional[str] = None,
    assignee: Optional[str] = None,
    completed_since: Optional[str] = None,
    modified_since: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """List tasks from a project or workspace.

    Args:
        ctx: The run context with dependencies.
        project_gid: The GID of the project to list tasks from.
        workspace_gid: The GID of the workspace to list tasks from.
        assignee: Filter tasks by assignee (can be 'me' or a user GID).
        completed_since: ISO 8601 datetime or 'now' to filter by completion date.
        modified_since: ISO 8601 datetime to filter by last modified date.

    Returns:
        List of tasks with their basic information.
    """
    params = {}

    if not project_gid and not workspace_gid:
        raise ModelRetry(
            "Either project_gid or workspace_gid is required to list tasks."
        )

    if project_gid:
        endpoint = f"projects/{project_gid}/tasks"
    else:
        endpoint = "tasks"
        params["workspace"] = workspace_gid

    if assignee:
        params["assignee"] = assignee
    if completed_since:
        params["completed_since"] = completed_since
    if modified_since:
        params["modified_since"] = modified_since

    response = await _make_asana_request(ctx, "get", endpoint, params=params)
    return response.get("data", [])


@asana_agent.tool
async def get_task_details(ctx: RunContext[AsanaDeps], task_gid: str) -> Dict[str, Any]:
    """Get detailed information about a specific task.

    Args:
        ctx: The run context with dependencies.
        task_gid: The GID of the task to retrieve.

    Returns:
        Detailed task information.
    """
    response = await _make_asana_request(ctx, "get", f"tasks/{task_gid}")
    return response.get("data", {})


@asana_agent.tool
async def update_task(
    ctx: RunContext[AsanaDeps],
    task_gid: str,
    name: Optional[str] = None,
    notes: Optional[str] = None,
    due_on: Optional[str] = None,
    assignee: Optional[str] = None,
) -> Dict[str, Any]:
    """Update a task's details.

    Args:
        ctx: The run context with dependencies.
        task_gid: The GID of the task to update.
        name: New name for the task.
        notes: New description for the task.
        due_on: New due date (YYYY-MM-DD format).
        assignee: New assignee (user GID or 'me' or null to unassign).

    Returns:
        Updated task information.
    """
    data = {"data": {}}

    if name is not None:
        data["data"]["name"] = name
    if notes is not None:
        data["data"]["notes"] = notes
    if due_on is not None:
        data["data"]["due_on"] = due_on
    if assignee is not None:
        data["data"]["assignee"] = assignee

    response = await _make_asana_request(
        ctx, "put", f"tasks/{task_gid}", json_data=data
    )
    return response.get("data", {})


@asana_agent.tool
async def complete_task(
    ctx: RunContext[AsanaDeps], task_gid: str, completed: bool = True
) -> Dict[str, Any]:
    """Mark a task as complete or incomplete.

    Args:
        ctx: The run context with dependencies.
        task_gid: The GID of the task to update.
        completed: True to mark as complete, False to mark as incomplete.

    Returns:
        Updated task information.
    """
    data = {"data": {"completed": completed}}
    response = await _make_asana_request(
        ctx, "put", f"tasks/{task_gid}", json_data=data
    )
    return response.get("data", {})


@asana_agent.tool
async def create_comment(
    ctx: RunContext[AsanaDeps], task_gid: str, text: str
) -> Dict[str, Any]:
    """Add a comment to a task.

    Args:
        ctx: The run context with dependencies.
        task_gid: The GID of the task to comment on.
        text: The comment text.

    Returns:
        Created comment information.
    """
    data = {"data": {"text": text}}
    response = await _make_asana_request(
        ctx, "post", f"tasks/{task_gid}/stories", json_data=data
    )
    return response.get("data", {})


@asana_agent.tool
async def create_task(
    ctx: RunContext[AsanaDeps],
    name: str,
    workspace_gid: str,
    projects: Optional[List[str]] = None,
    notes: Optional[str] = None,
    assignee: Optional[str] = None,
    due_on: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a new task.

    Args:
        ctx: The run context with dependencies.
        name: The name of the task.
        workspace_gid: The GID of the workspace.
        projects: List of project GIDs to add the task to.
        notes: Task description.
        assignee: Assignee (can be 'me' or a user GID).
        due_on: Due date (YYYY-MM-DD format).

    Returns:
        Created task information.
    """
    data = {
        "data": {
            "name": name,
            "workspace": workspace_gid,
        }
    }

    if projects:
        data["data"]["projects"] = projects
    if notes is not None:
        data["data"]["notes"] = notes
    if assignee is not None:
        data["data"]["assignee"] = assignee
    if due_on is not None:
        data["data"]["due_on"] = due_on

    response = await _make_asana_request(ctx, "post", "tasks", json_data=data)
    return response.get("data", {})


@asana_agent.tool
async def search_tasks(
    ctx: RunContext[AsanaDeps],
    workspace_gid: str,
    text: Optional[str] = None,
    assignee: Optional[str] = None,
    completed: Optional[bool] = None,
    projects: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Search for tasks in a workspace.

    Args:
        ctx: The run context with dependencies.
        workspace_gid: The GID of the workspace to search in.
        text: Text to search for in task names and descriptions.
        assignee: Filter by assignee (can be 'me' or a user GID).
        completed: Filter by completion status.
        projects: List of project GIDs to filter by.

    Returns:
        List of matching tasks.
    """
    params = {
        "workspace": workspace_gid,
    }

    if text:
        params["text"] = text
    if assignee:
        params["assignee"] = assignee
    if completed is not None:
        params["completed"] = str(completed).lower()
    if projects:
        params["projects"] = ",".join(projects)

    response = await _make_asana_request(ctx, "get", "tasks/search", params=params)
    return response.get("data", [])
