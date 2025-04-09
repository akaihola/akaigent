import asyncio
import os
import sys
import typer
from typing import Any, Dict

import logfire
from dotenv import load_dotenv
from logfire import ConsoleOptions

from akaigent.agent_dependencies import Deps
from akaigent.agent_tools.asana.rag import RagSystem

load_dotenv()

app = typer.Typer()

logfire.configure(
    send_to_logfire="if-token-present", console=ConsoleOptions(min_log_level="info")
)


class FilteredStderr:
    def __init__(self, original_stderr):
        self.original_stderr = original_stderr

    def write(self, data):
        if "Delete of nonexisting embedding ID" in data:
            return  # suppress this line
        self.original_stderr.write(data)

    def flush(self):
        self.original_stderr.flush()


sys.stderr = FilteredStderr(sys.stderr)


async def initialize_dependencies() -> Deps:
    """Initialize all dependencies required by the agent."""
    # Get environment variables
    asana_token = os.getenv("ASANA_TOKEN")
    if not asana_token:
        raise ValueError("ASANA_TOKEN environment variable is required")

    # Initialize RAG system
    rag_storage_path = os.getenv("RAG_STORAGE_PATH", "./asana_rag_db")
    embedding_model = os.getenv("EMBEDDING_MODEL", "openai:text-embedding-ada-002")

    use_openrouter = os.getenv("USE_OPENROUTER", "false").lower() == "true"
    if use_openrouter:
        openai_api_key = os.getenv("OPENROUTER_API_KEY")
        openai_api_base = os.getenv("OPENROUTER_API_BASE_URL")
        if not openai_api_key or not openai_api_base:
            raise ValueError(
                "Both OPENROUTER_API_KEY and OPENROUTER_API_BASE_URL must be set when USE_OPENROUTER=true"
            )
    else:
        openai_api_key = os.getenv("OPENAI_API_KEY")
        openai_api_base = None
        if not openai_api_key:
            raise ValueError(
                "OPENAI_API_KEY environment variable is required when USE_OPENROUTER is false"
            )

    rag_system = RagSystem(
        storage_path=rag_storage_path,
        embedding_model=embedding_model,
        openai_api_key=openai_api_key,
        openai_api_base=openai_api_base,
    )

    # Ensure the RAG system is initialized
    await rag_system.initialize()

    return Deps(
        client=None,  # type: ignore
        asana_client=None,  # type: ignore
        rag_system=rag_system,
    )


@app.command()
def rag_info():
    """
    Display information about the RAG system.
    """
    deps = asyncio.run(initialize_dependencies())
    rag_system = deps.rag_system

    num_tasks = rag_system.collection.count()
    print(f"Number of tasks in RAG system: {num_tasks}")

    results = rag_system.collection.get(include=["metadatas", "embeddings"])

    if results and results["metadatas"]:
        embeddings = results.get("embeddings", [])
        for idx, metadata in enumerate(results["metadatas"]):
            if metadata:
                title = metadata.get("task_name", "No title")
                truncated_title = title[:80]
                embedding = None
                if embeddings is not None and len(embeddings) > idx:
                    embedding = embeddings[idx]
                embedding_stats = (
                    f"Embedding length: {len(embedding)}"
                    if embedding is not None and len(embedding) > 0
                    else "No embedding"
                )
                print(f"- {truncated_title} ({embedding_stats})")
            else:
                print("- No metadata")
    else:
        print("No tasks found in RAG system.")


@app.command()
def reindex_asana():
    """
    Empty the RAG, fetch all incomplete Asana tasks, and index them.
    """
    import os
    import asyncio
    from akaigent.agent_tools.asana.client import AsanaClient

    async def reindex_asana_main():
        # Load environment variables
        asana_token = os.getenv("ASANA_TOKEN")
        if not asana_token:
            raise ValueError("ASANA_TOKEN environment variable is required")

        use_openrouter = os.getenv("USE_OPENROUTER", "false").lower() == "true"
        if use_openrouter:
            openai_api_key = os.getenv("OPENROUTER_API_KEY")
            openai_api_base = os.getenv("OPENROUTER_API_BASE_URL")
            if not openai_api_key or not openai_api_base:
                raise ValueError(
                    "Both OPENROUTER_API_KEY and OPENROUTER_API_BASE_URL must be set when USE_OPENROUTER=true"
                )
        else:
            openai_api_key = os.getenv("OPENAI_API_KEY")
            openai_api_base = None
            if not openai_api_key:
                raise ValueError(
                    "OPENAI_API_KEY environment variable is required when USE_OPENROUTER is false"
                )

        rag_storage_path = os.getenv("RAG_STORAGE_PATH", "./asana_rag_db")
        embedding_model = os.getenv("EMBEDDING_MODEL", "openai:text-embedding-ada-002")

        # Initialize clients
        asana_client = AsanaClient(asana_token)
        rag_system = RagSystem(
            storage_path=rag_storage_path,
            embedding_model=embedding_model,
            openai_api_key=openai_api_key,
            openai_api_base=openai_api_base,
        )
        await rag_system.initialize()

        # Clear RAG
        print("Clearing RAG database...")
        await rag_system.clear()
        print("RAG cleared.")

        # Fetch all workspaces
        workspaces = await asana_client.get_workspaces()
        print(f"Found {len(workspaces)} workspaces.")

        total_tasks = 0
        for ws in workspaces:
            ws_id = ws.get("gid")
            ws_name = ws.get("name", "")
            print(f"Processing workspace '{ws_name}' ({ws_id})...")

            # List users in workspace
            users = await asana_client.get_users(ws_id)
            print(f"  Found {len(users)} users.")

            # Fetch and index tasks assigned to each user
            for user in users:
                user_gid = user.get("gid")
                user_name = user.get("name", "")
                print(
                    f"  Fetching incomplete tasks for user '{user_name}' ({user_gid})..."
                )
                try:
                    user_tasks = await asana_client.get_tasks(
                        workspace_gid=ws_id,
                        assignee=user_gid,
                        completed_since="now",
                    )
                except Exception as e:
                    print(f"    Error fetching tasks for user {user_name}: {e}")
                    continue

                print(f"    Found {len(user_tasks)} tasks.")
                total_tasks += len(user_tasks)

                for task in user_tasks:
                    try:
                        await rag_system.add_task(task)
                    except Exception as e:
                        print(f"      Error indexing task {task.get('gid')}: {e}")

            # Fetching unassigned tasks requires Asana Premium (search API).
            # Skipping unassigned task indexing for now.
            # See: https://forum.asana.com/t/update-on-our-planned-api-changes-to-user-task-lists-a-k-a-my-tasks/103828

        print(f"Reindexing complete. Total tasks indexed: {total_tasks}")

    asyncio.run(reindex_asana_main())


@app.command()
def inspect_chromadb_cmd():
    """
    Inspect contents of the ChromaDB 'asana_tasks' collection.

    Connects to the local ChromaDB instance at './asana_rag_db', fetches all entries,
    and prints metadata, truncated document content, and embedding info for each task.
    """
    from akaigent.tools.inspect_chromadb import inspect_chromadb

    inspect_chromadb()


@app.command()
def prompt(
    query: list[str] = typer.Argument(..., help="Your prompt words"),
    new: bool = typer.Option(
        False, "--new", "-n", help="Start a new prompt without history"
    ),
    model: str = typer.Option(None, "--model", help="Language model to use"),
):
    """
    Run the agent with the given query.
    """
    from akaigent.agent import handle_query

    prompt_text = " ".join(query)
    handle_query(prompt_text, new_prompt=new, model_name=model)


@app.callback()
def main(query: str = typer.Option(None)):
    """
    Akaigent - Asana Task Assistant Agent
    """
    if query:
        # If a query is provided as a command-line argument, run the agent with it
        os.environ["QUERY"] = query  # Set the query as an environment variable
        from akaigent.agent import handle_query

        handle_query()


def entrypoint():
    app()


import sys
import traceback

if __name__ == "__main__":
    try:
        entrypoint()
    except Exception as e:
        print("=== Uncaught Exception ===")
        traceback.print_exc()
        print("==========================")
        sys.exit(1)
