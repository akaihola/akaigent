# Akaigent - Asana Task Management Agent

Akaigent is a conversational AI agent designed to help manage Asana tasks using natural language. It leverages the `pydantic-ai` library to understand user requests and interact with the Asana API through defined tools.

## Features

*   List tasks (filtered by project, assignee, completion status)
*   Get detailed information about specific tasks
*   Update task details (name, notes, due date, assignee)
*   Add comments to tasks
*   Mark tasks as complete
*   Create new tasks within projects
*   Search for tasks based on keywords

## Setup

### Requirements

*   Python 3.10+ (check `pyproject.toml` for the exact requirement)
*   An Asana account and a Personal Access Token.
*   A Google AI API Key (for the Gemini LLM).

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
GOOGLE_API_KEY="your_google_ai_api_key_here"
```

*   **ASANA_TOKEN:** Generate this from your Asana Developer Console settings.
*   **GOOGLE_API_KEY:** Obtain this from the Google AI Studio or Google Cloud Console.

## Running the Agent

Once installed and configured, you can run the agent. The `agent.py` currently includes an example prompt in its `main()` function.

**Using the installed script (defined in `pyproject.toml`):**

```bash
akaigent
```

**Using Python's module execution:**

```bash
python -m src.akaigent.agent
```

The agent will process the hardcoded request ("List my incomplete tasks from the Marketing project") and print the debug information and the final response to the console.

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
