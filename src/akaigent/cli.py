import typer
import os
import asyncio
from typing import Any, Dict

from dotenv import load_dotenv

from akaigent.agent_dependencies import Deps
from akaigent.agent_tools.asana.rag import RagSystem

load_dotenv()

app = typer.Typer()


async def initialize_dependencies() -> Deps:
    """Initialize all dependencies required by the agent."""
    # Get environment variables
    asana_token = os.getenv("ASANA_TOKEN")
    if not asana_token:
        raise ValueError("ASANA_TOKEN environment variable is required")

    # Initialize RAG system
    rag_storage_path = os.getenv("RAG_STORAGE_PATH", "./asana_rag_db")
    embedding_model = os.getenv("EMBEDDING_MODEL", "openai:text-embedding-ada-002")
    openai_api_key = os.environ["OPENAI_API_KEY"]

    rag_system = RagSystem(
        storage_path=rag_storage_path,
        embedding_model=embedding_model,
        openai_api_key=openai_api_key,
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

    results = rag_system.collection.get(include=["metadatas"])

    if results and results["metadatas"]:
        for metadata in results["metadatas"]:
            if metadata:
                title = metadata.get("name", "No title")
                truncated_title = title[:80]
                embedding = metadata.get("embedding")
                embedding_stats = (
                    f"Embedding stats: {len(embedding)=}"
                    if embedding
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

        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required")

        rag_storage_path = os.getenv("RAG_STORAGE_PATH", "./asana_rag_db")
        embedding_model = os.getenv("EMBEDDING_MODEL", "openai:text-embedding-ada-002")

        # Initialize clients
        asana_client = AsanaClient(asana_token)
        rag_system = RagSystem(
            storage_path=rag_storage_path,
            embedding_model=embedding_model,
            openai_api_key=openai_api_key,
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

            # Fetch and index unassigned tasks
            print(f"  Fetching incomplete unassigned tasks...")
            try:
                unassigned_tasks = await asana_client.get_tasks(
                    workspace_gid=ws_id,
                    assignee="none",
                    completed_since="now",
                )
            except Exception as e:
                print(f"    Error fetching unassigned tasks: {e}")
                unassigned_tasks = []

            print(f"    Found {len(unassigned_tasks)} unassigned tasks.")
            total_tasks += len(unassigned_tasks)

            for task in unassigned_tasks:
                try:
                    await rag_system.add_task(task)
                except Exception as e:
                    print(f"      Error indexing task {task.get('gid')}: {e}")

        print(f"Reindexing complete. Total tasks indexed: {total_tasks}")

    asyncio.run(reindex_asana_main())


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


if __name__ == "__main__":
    entrypoint()
