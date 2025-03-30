from __future__ import annotations

from dotenv import load_dotenv
import asyncio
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
    openai_api_key = os.getenv("OPENAI_API_KEY")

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


# Create the agent
asana_rag_agent = Agent(
    "openai:gpt-4o",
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


async def async_main():
    """Run the agent with a sample query."""
    logfire.configure(send_to_logfire="if-token-present")

    # Check if command-line arguments are provided
    if len(sys.argv) < 2:
        print("Usage: akaigent <your query about Asana tasks>")
        sys.exit(1)

    # Join command-line arguments to form the query
    query = " ".join(sys.argv[1:])
    print(f"Processing query: {query}")

    try:
        deps = await initialize_dependencies()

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
