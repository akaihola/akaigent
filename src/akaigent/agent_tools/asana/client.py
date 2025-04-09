from __future__ import annotations

import asyncio
from typing import Any

import asana
from logfire import span
from tenacity import retry, stop_after_attempt, wait_exponential


class AsanaClient:
    """Client for interacting with the Asana API."""

    def __init__(self, personal_access_token: str):
        """Initialize the Asana client.

        Args:
            personal_access_token: Asana personal access token

        """
        configuration = asana.Configuration()
        configuration.access_token = personal_access_token
        self.client = asana.ApiClient(configuration=configuration)
        # Opt into new Asana API versions
        self.client.headers = {
            "Asana-Enable": "new_user_task_lists,new_project_templates",
        }

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def get_workspaces(self) -> list[dict[str, Any]]:
        """Get all workspaces the user has access to."""
        with span("Getting Asana workspaces"):
            # Run in a thread to avoid blocking
            loop = asyncio.get_event_loop()
            workspaces_api_instance = asana.WorkspacesApi(self.client)
            opts = {
                "limit": 50,
                "opt_fields": "name,offset,path,uri",
            }
            workspaces = await loop.run_in_executor(
                None,
                workspaces_api_instance.get_workspaces,
                opts,
            )
            return list(workspaces)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def get_projects(self, workspace_gid: str) -> list[dict[str, Any]]:
        """Get all projects in a workspace."""
        with span("Getting Asana projects", workspace_gid=workspace_gid):
            loop = asyncio.get_event_loop()
            projects_api_instance = asana.ProjectsApi(self.client)
            opts = {
                "limit": 50,
                "workspace": workspace_gid,
                "archived": False,
                "opt_fields": "name,path,permalink_url,uri",
            }
            projects = await loop.run_in_executor(
                None,
                projects_api_instance.get_projects,
                opts,
            )
            return list(projects)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def get_users(self, workspace_gid: str) -> list[dict[str, Any]]:
        """Get all users (assignees) in a workspace.

        :param workspace_gid: Workspace GID
        :return: List of user dicts with 'gid', 'name', 'email'
        """
        with span("Getting Asana users", workspace_gid=workspace_gid):
            loop = asyncio.get_event_loop()
            users_api_instance = asana.UsersApi(self.client)
            opts = {
                "workspace": workspace_gid,
                "limit": 100,
                "opt_fields": "gid,name,email",
            }
            users = await loop.run_in_executor(None, users_api_instance.get_users, opts)
            return list(users)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def get_sections(self, project_gid: str) -> list[dict[str, Any]]:
        """Get all sections in a project."""
        with span("Getting Asana project sections", project_gid=project_gid):
            loop = asyncio.get_event_loop()
            sections_api_instance = asana.SectionsApi(self.client)
            opts = {"limit": 50, "opt_fields": "name"}
            sections = await loop.run_in_executor(
                None,
                sections_api_instance.get_sections_for_project,
                project_gid,
                opts,
            )
            return list(sections)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def get_tasks(
        self,
        workspace_gid: str | None = None,
        project_gid: str | None = None,
        section_gid: str | None = None,
        completed_since: str | None = None,
        modified_since: str | None = None,
        assignee: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get tasks from Asana based on provided filters.

        :param workspace_gid: Workspace GID to filter tasks
        :param project_gid: Project GID to filter tasks
        :param section_gid: Section GID to filter tasks
        :param completed_since: Only return tasks not completed since this time
        :param modified_since: Only return tasks modified since this time
        :param assignee: User GID to filter assigned tasks, or "none" for unassigned
        :return: List of task dicts
        """
        opts = {
            "limit": 50,
            "opt_fields": "gid,name,notes,completed,due_on,assignee,workspace,created_at,modified_at,projects",
        }
        if workspace_gid:
            opts["workspace"] = workspace_gid
        if project_gid:
            opts["project"] = project_gid
        if section_gid:
            opts["section"] = section_gid
        if completed_since:
            opts["completed_since"] = completed_since
        if modified_since:
            opts["modified_since"] = modified_since
        if assignee is not None:
            opts["assignee"] = assignee
        with span("Getting Asana tasks", opts=opts):
            loop = asyncio.get_event_loop()
            tasks_api_instance = asana.TasksApi(self.client)
            try:
                tasks = await loop.run_in_executor(
                    None,
                    tasks_api_instance.get_tasks,
                    opts,
                )
                return list(tasks)
            except Exception as e:
                print(
                    f"[AsanaClient.get_tasks] Error fetching tasks with parameters: {opts}",
                )
                print(f"[AsanaClient.get_tasks] Exception: {e!r}")
                # If it's an ApiException, print more details
                if e.__class__.__name__ == "ApiException":
                    for attr in ["status", "reason", "body", "headers"]:
                        val = getattr(e, attr, None)
                        if val:
                            print(f"[AsanaClient.get_tasks] ApiException {attr}: {val}")
                # Attempt to log response content if available
                response = getattr(e, "response", None)
                if response is not None:
                    try:
                        content = getattr(response, "text", None) or getattr(
                            response,
                            "content",
                            None,
                        )
                        if content:
                            print(
                                f"[AsanaClient.get_tasks] Error response content: {content}",
                            )
                    except Exception as resp_ex:
                        print(
                            f"[AsanaClient.get_tasks] Could not read error response content: {resp_ex}",
                        )
                raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def get_task(self, task_gid: str) -> dict[str, Any]:
        """Get a specific task by ID."""
        with span("Getting Asana task", task_gid=task_gid):
            loop = asyncio.get_event_loop()
            tasks_api_instance = asana.TasksApi(self.client)
            task = await loop.run_in_executor(
                None,
                tasks_api_instance.get_task,
                task_gid,
                {
                    "opt_fields": "gid,name,notes,completed,due_on,assignee,workspace,created_at,modified_at,projects",
                },
            )
            return task

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def update_task(
        self,
        task_gid: str,
        task_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Update a task with new data."""
        with span("Updating Asana task", task_gid=task_gid, task_data=task_data):
            loop = asyncio.get_event_loop()
            tasks_api_instance = asana.TasksApi(self.client)
            updated_task = await loop.run_in_executor(
                None,
                tasks_api_instance.update_task,
                task_gid,
                task_data,
            )
            return updated_task

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def create_task(self, task_data: dict[str, Any]) -> dict[str, Any]:
        """Create a new task."""
        with span("Creating Asana task", task_data=task_data):
            loop = asyncio.get_event_loop()
            tasks_api_instance = asana.TasksApi(self.client)
            task = await loop.run_in_executor(
                None,
                tasks_api_instance.create_task,
                task_data,
            )
            return task
