# Akaigent - Project Planning Document

## Project Overview

Akaigent is a conversational AI agent designed to help manage Asana tasks using natural language. It leverages the `pydantic-ai` library to understand user requests and interact with the Asana API through defined tools, enhanced by a local Retrieval-Augmented Generation (RAG) system for efficient task searching.

## Architecture

### Core Components

1. **Agent System**
   - Built on `pydantic-ai` for natural language understanding and tool execution
   - Maintains conversation history for context
   - Handles user queries and delegates to appropriate tools

2. **Asana Integration**
   - `AsanaClient`: Wrapper around the official Asana API client
   - Handles authentication and API communication
   - Implements retry logic for resilience

3. **RAG System**
   - Local ChromaDB-based vector database
   - Stores embeddings of Asana tasks for semantic search
   - Enables natural language search without premium Asana features
   - Automatically syncs with Asana to maintain up-to-date information

4. **Agent Tools**
   - Task Search: `get_tasks_from_rag`
   - Task Management: `get_asana_task`, `update_asana_task`, `create_asana_task`
   - Workspace/Project Management: `list_asana_workspaces`, `list_asana_projects`
   - Synchronization: `sync_all_asana_tasks`, `sync_recent_changes`

### Data Flow

1. User submits a natural language query
2. Agent processes the query and determines required tools
3. Before any Asana interaction, the RAG system is synchronized with recent changes
4. Agent executes the appropriate tools (search, create, update)
5. Results are formatted and returned to the user
6. Conversation history is maintained for context in future interactions

## Project Structure

```
akaigent/
├── .env                  # Environment variables (gitignored)
├── .env.example          # Example environment variables
├── pyproject.toml        # Project configuration and dependencies
├── README.md             # Project documentation
├── asana_rag_db/         # Local storage for RAG system
└── src/
    └── akaigent/
        ├── __init__.py
        ├── agent.py                # Main agent implementation
        ├── agent_dependencies.py   # Dependencies for the agent
        ├── agent_prompts.py        # System prompt for the agent
        └── agent_tools/
            ├── __init__.py
            └── asana/
                ├── __init__.py
                ├── client.py       # Asana API client
                ├── functions.py    # Agent tool functions
                ├── rag.py          # RAG system implementation
                └── task.py         # Asana task model
```

## Development Guidelines

### Code Style

- **Python Version**: 3.10+ required
- **Style Guide**: Follow PEP 8 conventions
- **Type Hints**: Use type hints throughout the codebase
- **Docstrings**: Use Google-style docstrings for all functions and classes
- **Formatting**: Use Black for code formatting

### Design Patterns

- **Dependency Injection**: Dependencies are injected into the agent via the `Deps` class
- **Async/Await**: Asynchronous programming for non-blocking operations
- **Retry Pattern**: Implemented with tenacity for resilient API calls
- **Repository Pattern**: RAG system abstracts storage and retrieval operations

### Error Handling

- Use explicit exception handling with appropriate error messages
- Implement retries for transient failures in API calls
- Log errors with context using logfire

### Testing

- Implement unit tests for all components
- Use pytest as the testing framework
- Mock external dependencies (Asana API, OpenAI) for testing
- Test both success and failure paths

## Environment Configuration

Required environment variables:
- `ASANA_TOKEN`: Personal Access Token for Asana API
- `OPENAI_API_KEY`: API key for OpenAI (used for embeddings and LLM)

Optional environment variables:
- `RAG_STORAGE_PATH`: Path to store the RAG database (default: "./asana_rag_db")
- `EMBEDDING_MODEL`: Model to use for embeddings (default: "openai:text-embedding-ada-002")
- `LANGUAGE_MODEL`: LLM to use (default: "google-gla:gemini-2.5-pro-exp-03-25")
- `LOGFIRE_TOKEN`: Token for logfire logging (optional)

## Future Enhancements

1. **Additional Asana Features**
   - Support for task comments
   - Task attachments
   - Custom fields
   - Team management

2. **Enhanced RAG Capabilities**
   - Support for more embedding models
   - Improved filtering and search capabilities
   - Hybrid search (keyword + semantic)

3. **User Experience**
   - Web interface
   - Email notifications
   - Signal/Telegram/WhatsApp integration

4. **Performance Optimizations**
   - Batch processing for large workspaces
   - Caching frequently accessed data
   - Incremental updates to RAG system

## Constraints

- Requires Asana Personal Access Token with appropriate permissions
- OpenAI API key required for embeddings and LLM functionality
- Local storage needed for the RAG database
- Python 3.10+ required