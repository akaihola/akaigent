from __future__ import annotations

import asyncio
import json
import os
import sys

import openai
from dotenv import load_dotenv
from httpx import AsyncClient
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_core import to_jsonable_python

from akaigent.agent_dependencies import Deps
from akaigent.agent_prompts import SYSTEM_PROMPT
from akaigent.agent_tools.asana.client import AsanaClient
from akaigent.agent_tools.asana.functions import (
    create_asana_task,
    get_asana_task,
    get_tasks_from_rag,
    list_asana_projects,
    list_asana_workspaces,
    sync_all_asana_tasks,
    update_asana_task,
)
from akaigent.agent_tools.asana.rag import RagSystem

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

    use_openrouter = os.getenv("USE_OPENROUTER", "false").lower() == "true"
    if use_openrouter:
        openai_api_key = os.getenv("OPENROUTER_API_KEY")
        openai_api_base = os.getenv("OPENROUTER_API_BASE_URL")
        if not openai_api_key or not openai_api_base:
            raise ValueError(
                "Both OPENROUTER_API_KEY and OPENROUTER_API_BASE_URL must be set when USE_OPENROUTER=true",
            )
        # Set OpenAI SDK globals for OpenRouter
        openai.api_key = openai_api_key
        openai.base_url = openai_api_base
    else:
        openai_api_key = os.getenv("OPENAI_API_KEY")
        openai_api_base = None
        if not openai_api_key:
            raise ValueError(
                "OPENAI_API_KEY environment variable is required when USE_OPENROUTER is false",
            )
        # Set OpenAI SDK globals for OpenAI
        openai.api_key = openai_api_key
        openai.base_url = None

    rag_system = RagSystem(
        storage_path=rag_storage_path,
        embedding_model=embedding_model,
        openai_api_key=openai_api_key,
        openai_api_base=openai_api_base,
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


async def async_main(
    query: str,
    new_prompt: bool = False,
    model_name: str | None = None,
):
    """Run the agent with the given query and options."""
    # logfire.configure moved to cli.py to enable debug logs during CLI commands

    if not query:
        print("Error: Query cannot be empty.")
        sys.exit(1)

    if model_name is None:
        model_name = os.getenv("LANGUAGE_MODEL", DEFAULT_MODEL)

    print(f"Using model: {model_name}")
    print(f"Processing query: '{query}'")

    # Determine the model name: CLI > Env Var > Default

    deps = await initialize_dependencies()

    # --- History Management ---
    messages_for_run = None  # Initialize as None
    if not new_prompt:
        try:
            with open(HISTORY_FILE) as f:
                history_data = json.load(f)
                # Deserialize JSON data into pydantic-ai message objects
                try:
                    messages_for_run = ModelMessagesTypeAdapter.validate_python(
                        history_data,
                    )
                    print(f"Loaded {len(history_data)} messages from previous session.")
                except Exception as e:  # Catch potential validation errors
                    print(
                        f"Warning: Could not validate history data from {HISTORY_FILE}: {e}. Starting new session.",
                    )
        except FileNotFoundError:
            print("No previous history found. Starting new session.")
        except json.JSONDecodeError:
            print(
                f"Warning: Could not decode history file {HISTORY_FILE}. Starting new session.",
            )
        except Exception as e:  # Catch other potential file reading errors
            print(
                f"Warning: Error reading history file {HISTORY_FILE}: {e}. Starting new session.",
            )
    else:
        print("Starting new conversation (-n flag detected).")
        # Ensure any existing history file is removed when starting fresh
        if os.path.exists(HISTORY_FILE):
            os.remove(HISTORY_FILE)

    # Create the agent with the determined model
    use_openrouter = os.getenv("USE_OPENROUTER", "false").lower() == "true"
    if use_openrouter:
        openai_api_key = os.getenv("OPENROUTER_API_KEY")
        openai_api_base = os.getenv("OPENROUTER_API_BASE_URL")
        if not openai_api_key or not openai_api_base:
            raise ValueError(
                "Both OPENROUTER_API_KEY and OPENROUTER_API_BASE_URL must be set when USE_OPENROUTER=true",
            )
        provider = OpenAIProvider(
            api_key=openai_api_key,
            base_url=openai_api_base,
        )
        model_obj = OpenAIModel(model_name, provider=provider)
        asana_rag_agent = Agent(
            model_obj,
            system_prompt=SYSTEM_PROMPT,
            deps_type=Deps,
            retries=2,
        )
    else:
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
        try:
            result = await asana_rag_agent.run(
                query,
                deps=deps,
                message_history=messages_for_run,
            )
            print("\nAgent response:")
            print(result.data)
        except Exception:
            import traceback

            print("=== Exception inside agent.run() ===")
            traceback.print_exc()
            print("===================================")
            raise

        # --- Save History ---
        try:
            # Get all messages from the result
            updated_messages = result.all_messages()
            # Convert messages to a JSON-serializable format
            history_to_save = to_jsonable_python(updated_messages)
            with open(HISTORY_FILE, "w") as f:
                json.dump(history_to_save, f, indent=2)  # Save the serializable history
        except AttributeError:
            print(
                "Warning: Could not find history attribute on agent or result to save.",
            )
        except Exception as e:  # Catch potential serialization or file writing errors
            print(f"Warning: Could not save history to {HISTORY_FILE}: {e}")


# Create the synchronous wrapper function for the entry point
def handle_query(query: str, new_prompt: bool = False, model_name: str | None = None):
    asyncio.run(async_main(query, new_prompt, model_name))


def main():
    handle_query()


if __name__ == "__main__":
    main()
