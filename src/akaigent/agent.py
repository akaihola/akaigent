from __future__ import annotations as _annotations

import argparse
import asyncio
import json
import logfire
import os
from dataclasses import dataclass
from devtools import debug
from dotenv import load_dotenv
from httpx import AsyncClient
from pathlib import Path
from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import ModelMessage, ModelMessagesTypeAdapter
from typing import Any, Dict, List, Optional

# Configure optional logging if logfire is set up
logfire.configure(send_to_logfire="if-token-present")

# Define path for conversation history
HISTORY_FILE = Path.home() / ".akaigent_history.json"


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
    - Use list_tasks to retrieve tasks from projects or workspaces. To find specific tasks based on criteria (like keywords), use this tool to list relevant tasks (usually incomplete ones) and then filter the results yourself based on the user's request.
    - Use get_task_details to look up specific task information
    - Use update_task to modify task details
    - Use create_comment to add comments to tasks
    - Use complete_task to mark tasks as complete
    - Use create_task to create new tasks

    Do NOT use the search_tasks tool, as it requires a premium account. Rely on list_tasks and filtering instead.

    Be concise but informative in your responses. Always confirm actions you've taken.
    """,
    deps_type=AsanaDeps,
    retries=2,
    instrument=True,
)


@asana_agent.tool
async def list_tasks(
    ctx: RunContext[AsanaDeps],
    project_name: Optional[str] = None,
    completed: bool = False,
) -> List[Dict[str, Any]]:
    """
    Retrieves a list of tasks from Asana, optionally filtering by project and completion status.
    """
    # Handle empty string project_name
    if isinstance(project_name, str) and not project_name.strip():
        project_name = None  # Treat empty string as None

    deps = ctx.deps
    headers = {"Authorization": f"Bearer {deps.asana_token}"}
    params: Dict[str, Any] = {"opt_fields": "name,notes,completed,due_on,assignee.name"}
    user_gid = None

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
                "opt_fields": "gid,name",  # Get GID and Name
            }
            project_response = await deps.client.get(
                f"{deps.base_url}/projects",
                headers=headers,
                params=project_search_params,
            )
            # Don't raise status here, project might just not be in *this* workspace
            if project_response.status_code == 200:
                projects = project_response.json()["data"]
                # Implement two-pass strategy for project matching
                found_project_gid = None
                found_project_name = None
                potential_matches = []  # Store potential matches for second pass

                # First pass: Exact match
                for project in projects:
                    potential_matches.append(project)  # Store for later check
                    if project["name"] == project_name:
                        found_project_gid = project["gid"]
                        found_project_name = project["name"]
                        print(
                            f"Found exact match project '{found_project_name}' (GID: {found_project_gid}) "
                            f"for query '{project_name}' in workspace {current_workspace_gid}"
                        )
                        break  # Exit exact match loop

                # Second pass: Check if actual project name is contained within the query
                if not found_project_gid:
                    for project in potential_matches:
                        # Check if the actual project name is a substring of the LLM's query
                        # and ensure it's not an empty string match
                        if project["name"] and project["name"] in project_name:
                            found_project_gid = project["gid"]
                            found_project_name = project["name"]
                            print(
                                f"Found contained match project '{found_project_name}' (GID: {found_project_gid}) "
                                f"for query '{project_name}' in workspace {current_workspace_gid}. Using this project."
                            )
                            break  # Exit containment match loop

                if found_project_gid:  # If exact or contained match was found
                    project_gid = found_project_gid
                    workspace_gid_for_project = current_workspace_gid
                    break  # Exit the outer workspace loop

                if project_gid:  # If exact match was found in this workspace
                    break  # Exit the outer workspace loop

        if not project_gid:
            # Be more specific if the query was tried but no suitable match found
            if project_name:
                return [
                    {
                        "error": f"Could not find an exact or contained match for project '{project_name}' in any accessible workspace."
                    }
                ]
            else:
                # Handle case where project_name wasn't specified at all
                return [{"error": "No project name specified for task listing."}]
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
    # Prepare common filters used by endpoints
    filter_params: Dict[str, Any] = {"opt_fields": params["opt_fields"]}
    filter_params["completed_since"] = "now" if not completed else None

    if project_gid:
        # Use the project-specific endpoint when project is known
        tasks_url = f"{deps.base_url}/projects/{project_gid}/tasks"
        tasks_response = await deps.client.get(
            tasks_url, headers=headers, params=filter_params
        )
    else:
        # No project specified, list tasks across a workspace.
        # Ensure workspace_gid was determined earlier (in the 'else' block of project finding)
        if not workspace_gid:
            # This case should ideally be prevented by earlier checks,
            # but fetch again as a fallback if needed.
            workspace_response = await deps.client.get(
                f"{deps.base_url}/workspaces", headers=headers
            )
            workspace_response.raise_for_status()
            workspaces = workspace_response.json()["data"]
            if not workspaces:
                return [{"error": "No workspaces found for the user."}]
            workspace_gid = workspaces[0]["gid"]  # Assume first

        if workspace_gid:
            tasks_url = f"{deps.base_url}/tasks"
            filter_params["workspace"] = workspace_gid
            tasks_response = await deps.client.get(
                tasks_url, headers=headers, params=filter_params
            )
        else:  # Should not happen if workspace fetch succeeded
            return [{"error": "Cannot list tasks without a project or workspace."}]

    tasks_response.raise_for_status()
    return tasks_response.json()["data"]


@asana_agent.tool
async def get_task_details(
    ctx: RunContext[AsanaDeps],
    task_id: str,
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
    task_id: str,
    name: Optional[str] = None,
    notes: Optional[str] = None,
    due_on: Optional[str] = None,
    assignee: Optional[str] = None,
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
    task_id: str,
    text: str,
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
    task_id: str,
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
    name: str,
    project_name: str,
    notes: Optional[str] = None,
    due_on: Optional[str] = None,
    assignee: Optional[str] = None,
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
    }
    project_response = await deps.client.get(
        f"{deps.base_url}/projects", headers=headers, params=project_search_params
    )
    # Don't raise status here, project might just not be in *this* workspace
    project_gid = None  # Initialize project_gid
    if project_response.status_code == 200:
        projects = project_response.json()["data"]
        # Implement two-pass strategy for project matching
        found_project_gid = None
        found_project_name = None
        potential_matches = []  # Store potential matches for second pass

        # First pass: Exact match
        for project in projects:
            potential_matches.append(project)  # Store for later check
            if project["name"] == project_name:
                found_project_gid = project["gid"]
                found_project_name = project["name"]
                print(
                    f"Found exact match project '{found_project_name}' (GID: {found_project_gid}) "
                    f"for query '{project_name}' in workspace {workspace_gid}"
                )
                break  # Exit exact match loop

        # Second pass: Check if actual project name is contained within the query
        if not found_project_gid:
            for project in potential_matches:
                # Check if the actual project name is a substring of the LLM's query
                # and ensure it's not an empty string match
                if project["name"] and project["name"] in project_name:
                    found_project_gid = project["gid"]
                    found_project_name = project["name"]
                    print(
                        f"Found contained match project '{found_project_name}' (GID: {found_project_gid}) "
                        f"for query '{project_name}' in workspace {workspace_gid}. Using this project."
                    )
                    break  # Exit containment match loop

        project_gid = (
            found_project_gid  # Assign found GID (will be None if nothing found)
        )

    if not project_gid:
        # If after checking the primary workspace, no suitable project was found
        # Note: This assumes create_task only searches the *first* workspace.
        # A more robust implementation might search all workspaces like list_tasks does.
        return {
            "error": f"Could not find an exact or contained match for project '{project_name}' in workspace {workspace_gid}."
        }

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




async def async_main():
    # Load environment variables from .env file
    load_dotenv()

    # Get Asana token from environment
    asana_token = os.getenv("ASANA_TOKEN")
    if not asana_token:
        print(
            "Error: ASANA_TOKEN environment variable is not set in .env file or system environment."
        )
        return  # Exit if token is missing

    # --- Argument Parsing ---
    parser = argparse.ArgumentParser(
        description="Run the Asana AI agent with conversation history."
    )
    parser.add_argument(
        "-n",
        "--new",
        action="store_true",
        help="Start a new conversation, discarding previous history.",
    )
    parser.add_argument(
        "prompt_parts",
        metavar="PROMPT",
        type=str,
        nargs="+",
        help="The prompt for the agent.",
    )
    args = parser.parse_args()
    prompt = " ".join(args.prompt_parts)

    # --- History Handling ---
    history: List[ModelMessage] = []
    if args.new:
        if HISTORY_FILE.exists():
            try:
                HISTORY_FILE.unlink()
                print(
                    f"Starting new conversation. Removed history file: {HISTORY_FILE}"
                )
            except OSError as e:
                print(f"Warning: Could not remove history file {HISTORY_FILE}: {e}")
        else:
            print("Starting new conversation.")
    else:
        if HISTORY_FILE.exists():
            try:
                history = ModelMessagesTypeAdapter.validate_json(
                    HISTORY_FILE.read_text()
                )
                print(f"Loaded conversation history from: {HISTORY_FILE}")
            except (json.JSONDecodeError, FileNotFoundError, TypeError, Exception) as e:
                print(
                    f"Warning: Could not load or parse history from {HISTORY_FILE}, starting fresh: {e}"
                )
                history = []  # Start fresh if loading/parsing fails
        else:
            print("No previous history found. Starting new conversation.")

    print(f"\nRunning agent with prompt: '{prompt}'")

    # Initialize HTTP client
    async with AsyncClient() as client:
        deps = AsanaDeps(
            client=client,
            asana_token=asana_token,
        )

        # Run the agent with the prompt and history
        result = await asana_agent.run(prompt, deps=deps, message_history=history)

        # --- Save History ---
        if result and result.all_messages():
            try:
                HISTORY_FILE.write_text(
                    ModelMessagesTypeAdapter.dump_json(result.all_messages(), indent=2),
                    encoding="utf-8",  # Add explicit encoding
                )
                # print(f"Saved conversation history to: {HISTORY_FILE}") # Optional: uncomment for verbose output
            except Exception as e:
                print(f"Warning: Could not save history to {HISTORY_FILE}: {e}")

        debug(result)  # Keep debug output for now
        # Print the final response data clearly
        if result and hasattr(result, "data"):
            print("\nAgent Response:")
            # Check if data is a list of dicts (like list_tasks) or a single dict
            if isinstance(result.data, list):
                for item in result.data:
                    print(f"- {item}")  # Print list items cleanly
            elif isinstance(result.data, dict):
                print(result.data)
            else:
                print(result.data)  # Print other types as is
        elif result:
            print("\nAgent Result (raw):")
            print(result)
        else:
            print("\nAgent did not produce a result.")


# Create the synchronous wrapper function for the entry point
def main():
    asyncio.run(async_main())
