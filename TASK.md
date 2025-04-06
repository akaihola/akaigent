# Akaigent Project Tasks

This file tracks all tasks, both completed and pending, for the Akaigent project.
The "Backlog" section is inverted: add new tasks to the top, priority grows downwards. Legend: `- [ ] A raw idea`, `- [x] An idea which has been decided to be implemented`.
Move an item from "Backlog" to the top of "In Progress" when work starts.
"In Progress" section legend: `- [ ] An item being planned`, `- [-] An item with planning complete, and code and test changes ongoing`, `- [x] An item whose implementation is complete, but documentation updates still ongoing`. Add subtasks as indented checkboxes, and mermaid diagrams below all items in \`\`\`mermaid \`\`\` blocks. Those may be added also when discovered during work.
Move an item from "In Progress" to the top of "Completed" when done.
"Completed" section legend: `- [x] An item with completed implementation, tests and documentation (YYYY-MM-DD)`.


## Backlog

- [ ] Create a web interface for the agent
- [ ] Add support for task attachments
- [ ] Add support for more embedding models
- [ ] Add support for task comments
- [ ] Performance optimizations
- [ ] Caching frequently accessed data
- [ ] Implement hybrid search (keyword + semantic)
- [ ] Incremental updates to RAG system
- [ ] Signal/Telegram/WhatsApp integration

## In Progress

- [x] Fix `reindex-asana` to fetch tasks per workspace, iterating over assignees and including unassigned tasks, compatible with recent Asana API changes (2025-04-06)
  - [x] Extend `AsanaClient.get_tasks()` to accept an optional `assignee` parameter (user gid or `"none"`)
  - [x] Add `AsanaClient.get_users(workspace_gid)` to list all users in a workspace
  - [x] Update CLI `reindex_asana_main()`:
    - [x] For each workspace:
      - [x] List all users
      - [x] For each user, fetch incomplete tasks assigned to them (`assignee=user_gid`)
      - [x] Fetch incomplete unassigned tasks (`assignee="none"`)
      - [x] Index all fetched tasks into RAG
  - [x] Add or update pytest tests:
    - [x] Test `get_users()` returns expected users
    - [x] Test `get_tasks()` with assignee returns correct tasks
    - [x] Test `get_tasks()` with `assignee="none"` returns unassigned tasks
    - [x] Test CLI reindexing indexes all tasks correctly
  - [x] Update `README.md` to document new behavior
  - [x] Verify everything works after Asana API changes

  ```mermaid
  flowchart TD
      Start([Start]) --> ClearRAG[Clear RAG database]
      ClearRAG --> ListWS[List Workspaces]
      ListWS --> LoopWS{For each Workspace}
      LoopWS --> ListUsers[List Users in Workspace]
      ListUsers --> LoopUsers{For each User}
      LoopUsers --> FetchUserTasks[Fetch incomplete tasks assigned to User]
      FetchUserTasks --> IndexUserTasks[Index User's tasks]
      IndexUserTasks --> LoopUsers
      LoopUsers --> FetchUnassigned[Fetch incomplete unassigned tasks]
      FetchUnassigned --> IndexUnassigned[Index unassigned tasks]
      IndexUnassigned --> LoopWS
      LoopWS --> Done([Done])
  ```
- [-] Implement unit tests for all components (pytest added as a dev dependency, tests for RAG system and agent.py added)
  - [ ] Add a true unit test for `AsanaClient.get_users` that mocks only the underlying Asana API calls

    **Purpose:** Verify that `AsanaClient.get_users`:
    - Calls `asana.UsersApi.get_users` with correct parameters
    - Correctly awaits the async execution
    - Returns the expected list of user dicts

    **Mocking Strategy:**
    - Patch `asana.UsersApi` constructor to return a mock instance
    - Patch `asyncio.get_event_loop` to return a mock event loop
    - Patch `run_in_executor` on the mock event loop to return a predefined fake user list

    **Test Data:**
    ```python
    fake_users = [
        {"gid": "1", "name": "Alice", "email": "alice@example.com"},
        {"gid": "2", "name": "Bob", "email": "bob@example.com"},
    ]
    ```

    **Test Implementation Outline:**
    ```python
    import pytest
    from unittest.mock import patch, MagicMock
    from akaigent.agent_tools.asana.client import AsanaClient

    @pytest.mark.asyncio
    async def test_get_users_returns_expected_users():
        fake_users = [
            {"gid": "1", "name": "Alice", "email": "alice@example.com"},
            {"gid": "2", "name": "Bob", "email": "bob@example.com"},
        ]

        with patch("asana.UsersApi") as mock_users_api_cls, \
             patch("asyncio.get_event_loop") as mock_get_event_loop:

            mock_users_api = MagicMock()
            mock_users_api.get_users = MagicMock()
            mock_users_api_cls.return_value = mock_users_api

            mock_loop = MagicMock()
            mock_loop.run_in_executor.return_value = fake_users
            mock_get_event_loop.return_value = mock_loop

            client = AsanaClient("fake-token")
            users = await client.get_users("workspace123")

            mock_users_api.get_users.assert_called_once()
            assert users == fake_users
    ```

    **Mermaid Diagram:**
    ```mermaid
    sequenceDiagram
        participant Test
        participant AsanaClient
        participant UsersApi (Mock)
        participant EventLoop (Mock)

        Test->>AsanaClient: instantiate with token
        Test->>EventLoop (Mock): patch get_event_loop
        Test->>UsersApi (Mock): patch UsersApi
        AsanaClient->>UsersApi (Mock): instantiate UsersApi
        AsanaClient->>EventLoop (Mock): get_event_loop()
        AsanaClient->>EventLoop (Mock): run_in_executor(None, UsersApi.get_users, opts)
        EventLoop (Mock)-->>AsanaClient: returns fake_users
        AsanaClient-->>Test: returns fake_users
        Test->>Test: assert users == fake_users
    ```

## Completed

- [x] Add a subcommand 'reindex-asana' to empty the RAG, list all incomplete Asana tasks, and index them (2025-04-06)
- [x] Add a subcommand for inspecting the content of the RAG system
- [x] Bug: Now the `rag_info` functionality is run when `akaigent` is invoked. The `akaigent rag-info` command is not recognized. Also I want a `prompt` subcommand which runs `handle_query()`, and if the first positional argument is not recoginzed as a subcommand, assume `prompt` and pass all positional arguments as the prompt.
- [x] Refactor CLI to support `-n` for new prompt without history (2025-04-06)
- [x] Implement conversation history
- [x] Implement agent tools
- [x] Implement RAG system
- [x] Implement Asana client
- [x] Create PLANNING.md (2025-04-04)
- [x] Create TASK.md (2025-04-04)
- [x] Initial project setup
