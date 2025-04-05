from __future__ import annotations

from dotenv import load_dotenv
import asyncio
import argparse
import json
import logfire
import os
import sys
from httpx import AsyncClient
from pydantic_core import to_jsonable_python
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessagesTypeAdapter

from akaigent.agent_dependencies import Deps
from akaigent.agent_prompts import SYSTEM_PROMPT
from akaigent import cli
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

HISTORY_FILE = ".akaigent_history.json"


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
    parser.add_argument(
        "-n",
        "--new",
        action="store_true",
        help="Start a new conversation, ignoring previous history.",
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

        # --- History Management ---
        history = []
        messages_for_run = None  # Initialize as None
        if not args.new:
            try:
                with open(HISTORY_FILE, "r") as f:
                    history_data = json.load(f)
                    # Deserialize JSON data into pydantic-ai message objects
                    try:
                        messages_for_run = ModelMessagesTypeAdapter.validate_python(
                            history_data
                        )
                        print(
                            f"Loaded {len(history_data)} messages from previous session."
                        )
                    except Exception as e:  # Catch potential validation errors
                        print(
                            f"Warning: Could not validate history data from {HISTORY_FILE}: {e}. Starting new session."
                        )
            except FileNotFoundError:
                print("No previous history found. Starting new session.")
            except json.JSONDecodeError:
                print(
                    f"Warning: Could not decode history file {HISTORY_FILE}. Starting new session."
                )
            except Exception as e:  # Catch other potential file reading errors
                print(
                    f"Warning: Error reading history file {HISTORY_FILE}: {e}. Starting new session."
                )
        else:
            print("Starting new conversation (-n flag detected).")
            # Ensure any existing history file is removed when starting fresh
            if os.path.exists(HISTORY_FILE):
                os.remove(HISTORY_FILE)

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
            # History is now managed internally by the agent instance
            # Pass deserialized messages using the message_history parameter
            result = await asana_rag_agent.run(
                query, deps=deps, message_history=messages_for_run
            )
            print("\nAgent response:")
            print(result.data)

            # --- Save History ---
            try:
                # Get all messages from the result
                updated_messages = result.all_messages()
                # Convert messages to a JSON-serializable format
                history_to_save = to_jsonable_python(updated_messages)
                with open(HISTORY_FILE, "w") as f:
                    json.dump(
                        history_to_save, f, indent=2
                    )  # Save the serializable history
            except AttributeError:
                print(
                    f"Warning: Could not find history attribute on agent or result to save."
                )
            except (
                Exception
            ) as e:  # Catch potential serialization or file writing errors
                print(f"Warning: Could not save history to {HISTORY_FILE}: {e}")
    except Exception as e:
        print(f"Error running agent: {e}")


# Create the synchronous wrapper function for the entry point
def handle_query():
    asyncio.run(async_main())


def main():
    handle_query()


if __name__ == "__main__":
    main()
