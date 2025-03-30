from __future__ import annotations

from dotenv import load_dotenv
import asyncio
import argparse
import logfire
import os
import sys
from httpx import AsyncClient
from pydantic_ai import Agent

from akaigent.agent_dependencies import Deps
from akaigent.agent_prompts import SYSTEM_PROMPT
from akaigent.agent_tools.asana.functions import (
    sync_all_asana_tasks,
    get_tasks_from_rag,
    list_asana_workspaces,
    list_asana_projects,
    get_asana_task,
    update_asana_task,
    create_asana_task,
)
from akaigent.agent_tools.asana.rag import RagSystem
from akaigent.agent_tools.asana.client import AsanaClient


load_dotenv()


async def initialize_dependencies():
    """Initialize all dependencies required by the agent."""
    # Get environment variables
    asana_token = os.getenv("ASANA_TOKEN")
    if not asana_token:
        raise ValueError("ASANA_TOKEN environment variable is required")

    # Initialize HTTP client
    client = AsyncClient()

    # Initialize Asana client
    asana_client = AsanaClient(personal_access_token=asana_token)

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
        client=client,
        asana_client=asana_client,
        rag_system=rag_system,
    )


# --- Agent Configuration ---
DEFAULT_MODEL = "google-gla:gemini-2.5-pro-exp-03-25"


async def async_main():
    """Run the agent with a sample query."""
    logfire.configure(send_to_logfire="if-token-present")

    # --- Argument Parsing ---
    parser = argparse.ArgumentParser(description="Asana Task Assistant Agent")
    parser.add_argument(
        "--model",
        type=str,
        help=f"Language model to use (e.g., 'openai:gpt-4o', 'google-gla:gemini-2.5-pro-exp-03-25'). Defaults to env var LANGUAGE_MODEL or '{DEFAULT_MODEL}'.",
        default=None,  # Default is None to check env var next
    )
    parser.add_argument("query", nargs="+", help="Your query about Asana tasks.")
    args = parser.parse_args()

    # Determine the model name: CLI > Env Var > Default
    model_name = args.model or os.getenv("LANGUAGE_MODEL", DEFAULT_MODEL)
    query = " ".join(args.query)

    if not query:
        print("Error: Query cannot be empty.")
        parser.print_help()
        sys.exit(1)

    print(f"Using model: {model_name}")
    print(f"Processing query: '{query}'")

    try:
        deps = await initialize_dependencies()

        # Create the agent with the determined model
        asana_rag_agent = Agent(
            model_name,
            system_prompt=SYSTEM_PROMPT,
            deps_type=Deps,
            retries=2,
        )

        # Register all tools
        asana_rag_agent.tool(sync_all_asana_tasks)
        asana_rag_agent.tool(get_tasks_from_rag)
        asana_rag_agent.tool(list_asana_workspaces)
        asana_rag_agent.tool(list_asana_projects)
        asana_rag_agent.tool(get_asana_task)
        asana_rag_agent.tool(update_asana_task)
        asana_rag_agent.tool(create_asana_task)

        async with deps.client:
            result = await asana_rag_agent.run(query, deps=deps)
            print("\nAgent response:")
            print(result.data)
    except Exception as e:
        print(f"Error running agent: {e}")


# Create the synchronous wrapper function for the entry point
def main():
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
