# Akaigent - Asana Task Management Agent

Akaigent is a conversational AI agent designed to help manage Asana tasks using natural language. It leverages the `pydantic-ai` library to understand user requests and interact with the Asana API through defined tools, enhanced by a local Retrieval-Augmented Generation (RAG) system for efficient task searching.

## Features

*   Search for tasks using natural language queries via a local RAG system (`get_tasks_from_rag`).
*   Get detailed information about specific Asana tasks (`get_asana_task`).
*   Update task details like name, notes (description), completion status, and due date (`update_asana_task`).
*   Create new tasks within workspaces and optionally projects (`create_asana_task`).
*   List available Asana workspaces (`list_asana_workspaces`).
*   List projects within a specific workspace (`list_asana_projects`).
*   Synchronize Asana tasks to the local RAG system (`sync_all_asana_tasks`).

## RAG System

A key component of Akaigent is its local Retrieval-Augmented Generation (RAG) system, built using ChromaDB. This system stores an indexed representation of your Asana tasks.

*   **Synchronization:** Tools like `sync_all_asana_tasks` populate the RAG system. Other tools like `create_asana_task`, `update_asana_task`, and `get_asana_task` automatically perform quick syncs (`sync_recent_changes`) and update the RAG with the latest task information.
*   **Searching:** The `get_tasks_from_rag` tool allows searching this local store using natural language, providing relevant tasks without needing direct Asana API calls for every search, which is especially useful for users without premium Asana features.

## Setup

### Requirements

*   Python 3.10+ (check `pyproject.toml` for the exact requirement)
*   An Asana account and a Personal Access Token.
*   An OpenAI API Key (for the GPT-4o LLM and embeddings).
*   Local storage for the ChromaDB-based RAG system (defaults to `./asana_rag_db`).

### Installation

1.  **Clone the repository:**
    ```bash
    git clone <your-repository-url>
    cd akaigent
    ```

2.  **Create a virtual environment (recommended):**
    ```bash
    python -m venv .venv
    source .venv/bin/activate  # On Windows use `.venv\Scripts\activate`
    ```

3.  **Install dependencies:**
    You can install the package and its dependencies using pip:
    ```bash
    pip install .
    ```
    Alternatively, for development or using the `requirements.txt`:
    ```bash
    pip install -r requirements.txt
    ```

### Environment Variables

The agent requires API keys to function. Create a `.env` file in the project root directory:

```dotenv
# .env
ASANA_TOKEN="your_asana_personal_access_token_here"
OPENAI_API_KEY="your_openai_api_key_here"
```

*   **ASANA_TOKEN:** Generate this from your Asana Developer Console settings.
*   **OPENAI_API_KEY:** Obtain this from your OpenAI account settings.
*   **RAG_STORAGE_PATH (Optional):** Path to store the local RAG database (defaults to './asana_rag_db').
*   **EMBEDDING_MODEL (Optional):** Embedding model to use for RAG (defaults to 'openai:text-embedding-ada-002'). Requires matching API key if using OpenAI.

## Running the Agent

Once installed and configured, you can run the agent. The `agent.py` currently includes an example prompt in its `main()` function.

**Using the installed script (defined in `pyproject.toml`):**

```bash
akaigent
```

In addition to the above commands, you can now use the `rag-info` subcommand to display information about the RAG system:

```bash
akaigent rag-info
```

You can also use the `reindex-asana` subcommand to clear the RAG database and reindex all incomplete tasks from your Asana workspaces:

```bash
akaigent reindex-asana
```

This will:
- Delete all existing task embeddings in the RAG.
- For each workspace:
  - Fetch all incomplete tasks assigned to each user
  - **Note:** Fetching unassigned tasks requires Asana Premium (search API) and is currently **skipped** for free accounts.
- Index all these tasks into the RAG for fast semantic search.
This approach complies with recent Asana API changes that require specifying an assignee or project when listing tasks, ensuring complete coverage of assigned and unassigned tasks.

**Important:** If an error occurs during embedding generation (e.g., API returns 404 Not Found), the `akaigent reindex-asana` command will now terminate immediately. This prevents silent failures and ensures data consistency. If you encounter such errors, verify your API credentials, model availability, or network connectivity before retrying.

**Using Python's module execution:**

```bash
python -m src.akaigent.agent
```

The agent will prompt you to enter a query about your Asana tasks and then process it, printing the final response to the console.

## Development

*   **Project Structure:** This project uses an `src/` layout. The main application code is in `src/akaigent/`.
*   **Build Tool:** [Flit](https://flit.pypa.io/en/stable/) is used for building and packaging. See `pyproject.toml`.
*   **Editable Install:** For development, install the package in editable mode:
    ```bash
    pip install -e .
    ```
    This allows you to modify the code and run it without reinstalling.
*   **Dependencies:** Runtime dependencies are listed in `pyproject.toml`. `requirements.txt` includes runtime and potentially additional development dependencies.

## License

This project is licensed under the terms specified in the `LICENSE` file.
