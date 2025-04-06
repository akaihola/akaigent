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
