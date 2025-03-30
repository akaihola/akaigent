from __future__ import annotations

import time

import asana
import asyncio
import chromadb
import os
from chromadb.config import Settings
from dataclasses import dataclass
from logfire import span, log
from openai import AsyncOpenAI
from pydantic_ai import ModelRetry, RunContext
from tenacity import retry, stop_after_attempt, wait_exponential
from typing import Any, Dict, List, Optional

from akaigent.agent import Deps


@dataclass
class AsanaTask:
    """Representation of an Asana task with essential fields."""

    gid: str
    name: str
    notes: str
    completed: bool
    due_on: Optional[str] = None
    assignee: Optional[Dict[str, Any]] = None
    workspace: Optional[Dict[str, str]] = None
    projects: Optional[List[Dict[str, str]]] = None
    created_at: Optional[str] = None
    modified_at: Optional[str] = None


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
            "Asana-Enable": "new_user_task_lists,new_project_templates"
        }

    @retry(
        stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def get_workspaces(self) -> List[Dict[str, Any]]:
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
                None, workspaces_api_instance.get_workspaces, opts
            )
            return list(workspaces)

    @retry(
        stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def get_projects(self, workspace_gid: str) -> List[Dict[str, Any]]:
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
                None, projects_api_instance.get_projects, opts
            )
            return list(projects)

    @retry(
        stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def get_sections(self, project_gid: str) -> List[Dict[str, Any]]:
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
        stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def get_tasks(
        self,
        workspace_gid: Optional[str] = None,
        project_gid: Optional[str] = None,
        section_gid: Optional[str] = None,
        completed_since: Optional[str] = None,
        modified_since: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get tasks from Asana based on provided filters."""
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
        with span("Getting Asana tasks", opts=opts):
            loop = asyncio.get_event_loop()
            tasks_api_instance = asana.TasksApi(self.client)
            tasks = await loop.run_in_executor(None, tasks_api_instance.get_tasks, opts)
            return list(tasks)

    @retry(
        stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def get_task(self, task_gid: str) -> Dict[str, Any]:
        """Get a specific task by ID."""
        with span("Getting Asana task", task_gid=task_gid):
            loop = asyncio.get_event_loop()
            tasks_api_instance = asana.TasksApi(self.client)
            task = await loop.run_in_executor(
                None,
                tasks_api_instance.get_task,
                task_gid,
                {
                    "opt_fields": "gid,name,notes,completed,due_on,assignee,workspace,created_at,modified_at,projects"
                },
            )
            return task

    @retry(
        stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def update_task(
        self, task_gid: str, task_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Update a task with new data."""
        with span("Updating Asana task", task_gid=task_gid, task_data=task_data):
            loop = asyncio.get_event_loop()
            tasks_api_instance = asana.TasksApi(self.client)
            updated_task = await loop.run_in_executor(
                None, tasks_api_instance.update_task, task_gid, task_data
            )
            return updated_task

    @retry(
        stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def create_task(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new task."""
        with span("Creating Asana task", task_data=task_data):
            loop = asyncio.get_event_loop()
            tasks_api_instance = asana.TasksApi(self.client)
            task = await loop.run_in_executor(
                None, tasks_api_instance.create_task, task_data
            )
            return task


class RagSystem:
    """Local RAG system for Asana tasks."""

    def __init__(
        self,
        storage_path: str = "./asana_rag_db",
        embedding_model: str = "openai:text-embedding-ada-002",
        openai_api_key: Optional[str] = None,
    ):
        """Initialize the RAG system.

        Args:
            storage_path: Path to store the ChromaDB database
            embedding_model: Model to use for embeddings
            openai_api_key: OpenAI API key for embeddings (if using OpenAI)
        """
        self.storage_path = storage_path
        self.embedding_model = embedding_model
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.client = None
        self.collection = None

        if self.embedding_model.startswith("openai:") and not self.openai_api_key:
            raise ValueError("OpenAI API key is required for OpenAI embedding models")

    async def initialize(self) -> None:
        """Initialize the RAG system."""
        with span("Initializing RAG system"):
            # Create directories if they don't exist
            os.makedirs(self.storage_path, exist_ok=True)

            # Initialize ChromaDB
            self.client = chromadb.PersistentClient(
                path=self.storage_path, settings=Settings(anonymized_telemetry=False)
            )

            # Get or create collection
            try:
                self.collection = self.client.get_collection(name="asana_tasks")
                log(
                    "info",
                    "Loaded existing RAG collection",
                    {"count": self.collection.count()},
                )
            except Exception:
                self.collection = self.client.create_collection(
                    name="asana_tasks", metadata={"hnsw:space": "cosine"}
                )
                log("info", "Created new RAG collection")

    async def get_embedding(self, text: str) -> List[float]:
        """Get embedding for text using the configured model."""
        with span("Generating embedding"):
            if self.embedding_model.startswith("openai:"):
                model_name = self.embedding_model.split(":", 1)[1]
                openai_client = AsyncOpenAI(api_key=self.openai_api_key)
                response = await openai_client.embeddings.create(
                    input=text, model=model_name
                )
                return response.data[0].embedding
            else:
                raise ValueError(f"Unsupported embedding model: {self.embedding_model}")

    async def add_task(self, task: Dict[str, Any]) -> None:
        """Add or update a task in the RAG system."""
        task_id = task["gid"]

        # Prepare text content for embedding
        text_content = f"Task: {task['name']}\n\nDescription: {task.get('notes', '')}"

        # Get metadata to store
        metadata = {
            "task_id": task_id,
            "task_name": task["name"],
            "completed": task.get("completed", False),
            "due_on": task.get("due_on", ""),
            "workspace_id": (
                task.get("workspace", {}).get("gid", "")
                if task.get("workspace")
                else ""
            ),
            "workspace_name": (
                task.get("workspace", {}).get("name", "")
                if task.get("workspace")
                else ""
            ),
            "created_at": task.get("created_at", ""),
            "modified_at": task.get("modified_at", ""),
        }

        # Add project information if available
        if task.get("projects"):
            project_ids = [p.get("gid") for p in task["projects"] if p.get("gid")]
            project_names = [p.get("name") for p in task["projects"] if p.get("name")]
            metadata["project_ids"] = ",".join(project_ids)
            metadata["project_names"] = ",".join(project_names)

        # Generate embedding
        embedding = await self.get_embedding(text_content)

        # Add to collection
        with span("Adding task to RAG"):
            # Check if the task already exists
            try:
                # Remove existing task if it exists
                self.collection.delete(ids=[task_id])
            except Exception:
                pass

            # Add the task
            self.collection.add(
                ids=[task_id],
                embeddings=[embedding],
                metadatas=[metadata],
                documents=[text_content],
            )

    async def delete_task(self, task_id: str) -> None:
        """Delete a task from the RAG system."""
        with span("Deleting task from RAG", task_id=task_id):
            try:
                self.collection.delete(ids=[task_id])
            except Exception as e:
                log("error", "Error deleting task from RAG", {"error": str(e)})

    async def search(
        self, query: str, filters: Optional[Dict[str, Any]] = None, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Search for tasks matching the query and filters."""
        with span("Searching RAG", query=query, filters=filters, limit=limit):
            # Convert filters to ChromaDB format if provided
            chroma_filter = None
            if filters:
                chroma_filter = {}
                for key, value in filters.items():
                    if key == "completed" and isinstance(value, bool):
                        chroma_filter[key] = {"$eq": value}
                    elif key in ["workspace_id", "project_ids"]:
                        if isinstance(value, str):
                            # For project_ids, check if the value is contained in the
                            # comma-separated string
                            if key == "project_ids":
                                chroma_filter[key] = {"$contains": value}
                            else:
                                chroma_filter[key] = {"$eq": value}

            # Generate query embedding
            query_embedding = await self.get_embedding(query)

            # Search collection
            results = self.collection.query(
                query_embeddings=[query_embedding], n_results=limit, where=chroma_filter
            )

            # Format results
            formatted_results = []
            if results["ids"] and len(results["ids"][0]) > 0:
                for i, task_id in enumerate(results["ids"][0]):
                    metadata = results["metadatas"][0][i]
                    document = results["documents"][0][i]
                    distance = (
                        results.get("distances", [[]])[0][i]
                        if "distances" in results
                        else None
                    )

                    formatted_results.append(
                        {
                            "task_id": task_id,
                            "metadata": metadata,
                            "content": document,
                            "relevance": (
                                1.0 - distance if distance is not None else None
                            ),
                        }
                    )

            return formatted_results


# Tool functions for the agent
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
            workspace_tasks = await ctx.deps.asana_client.get_tasks(
                workspace_gid=workspace_gid
            )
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
                project_tasks = await ctx.deps.asana_client.get_tasks(
                    project_gid=project_gid
                )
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
                    section_tasks = await ctx.deps.asana_client.get_tasks(
                        section_gid=section_gid
                    )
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
    completed: Optional[bool] = None,
    workspace_id: Optional[str] = None,
    project_id: Optional[str] = None,
    limit: Optional[int] = 10,
) -> List[Dict[str, Any]]:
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
            query=query, filters=filters, limit=limit or 10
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
                    for pid, pname in zip(project_ids, project_names)
                    if pid and pname
                ]

            formatted_results.append(formatted_task)

        return formatted_results


async def list_asana_workspaces(ctx: RunContext[Deps]) -> List[Dict[str, str]]:
    """List all Asana workspaces the user has access to.

    This tool allows viewing all available workspaces.
    """
    workspaces = await ctx.deps.asana_client.get_workspaces()
    return [{"id": w["gid"], "name": w["name"]} for w in workspaces]


async def list_asana_projects(
    ctx: RunContext[Deps], workspace_id: str
) -> List[Dict[str, str]]:
    """List all projects in a specific Asana workspace.

    Args:
        ctx: The run context
        workspace_id: The ID of the workspace to list projects from

    Returns:
        List of projects with ID and name
    """
    projects = await ctx.deps.asana_client.get_projects(workspace_id)
    return [{"id": p["gid"], "name": p["name"]} for p in projects]


async def get_asana_task(ctx: RunContext[Deps], task_id: str) -> Dict[str, Any]:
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
        "name": task["name"],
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
            "name": task["workspace"]["name"],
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
    name: Optional[str] = None,
    notes: Optional[str] = None,
    completed: Optional[bool] = None,
    due_on: Optional[str] = None,
) -> Dict[str, Any]:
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
    notes: Optional[str] = None,
    project_id: Optional[str] = None,
    due_on: Optional[str] = None,
) -> Dict[str, Any]:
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


# Helper function to sync recent changes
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

            # Get recently modified tasks in the workspace
            recent_tasks = await ctx.deps.asana_client.get_tasks(
                workspace_gid=workspace_gid, modified_since=yesterday
            )

            log(
                "info",
                f"Found {len(recent_tasks)} recently modified tasks"
                " in workspace {workspace['name']}",
            )

            # Update the RAG with recent tasks
            for task in recent_tasks:
                await ctx.deps.rag_system.add_task(task)
