# Akaigent Project Tasks

This file tracks all tasks, both completed and pending, for the Akaigent project.
The "Backlog" section is inverted: add new tasks to the top, priority grows downwards. Legend: `- [ ] A raw idea`, `- [x] An idea which has been decided to be implemented`.
Move an item from "Backlog" to the top of "In Progress" when work starts.
"In Progress" section legend: `- [ ] An item being planned`, `- [-] An item with planning complete, and code and test changes ongoing`, `- [x] An item whose implementation is complete, but documentation updates still ongoing`. Add subtasks as indented checkboxes, and mermaid diagrams below all items in ```mermaid ``` blocks. Those may be added also when discovered during work.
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
- [ ] Make sure asking for overdue tasks uses the due date filter when calling `get_tasks_from_rag`
- [ ] Add the ability to filter by due date in `get_tasks_from_rag`

## In Progress

- [x] Cache embeddings on disk to avoid recomputation (2025-04-09)
  - [x] Design normalization and hashing of embedding input text (task name + description)
  - [x] Implement disk-backed cache in `RagSystem.get_embedding()`
  - [x] Add unit tests: cache hit, cache miss, corrupted cache, permission errors
  - [x] Update README.md and docstrings
  - [x] Run `./run-tests.sh` to verify
  - [x] Move to Completed when done
  ```mermaid
  flowchart TD
      A[Add Task] --> B{Normalize text content}
      B --> C[Hash with SHA256]
      C --> D{Cache file exists?}
      D -- Yes --> E[Load embedding from disk]
      D -- No --> F[Call OpenAI API]
      F --> G[Save embedding to disk]
      E --> H[Return embedding]
      G --> H
  ```

- [ ] Make `akaigent reindex-asana` terminate immediately on first embedding generation error
  - [ ] Detect 404 or other embedding API errors during reindexing
  - [ ] Raise an exception or exit process on first such error
  - [ ] Add unit test to verify early termination behavior
  - [ ] Update documentation if needed


- [ ] Refactor duplicated environment variable handling for OpenRouter and OpenAI
  - [ ] Identify duplicated code in cli.py and agent.py
  - [ ] Extract common logic into shared helpers
  - [ ] Update cli.py and agent.py to use helpers
  - [ ] Add unit tests for helpers
  - [ ] Verify existing tests pass

- [x] Add support for OpenRouter models (2025-04-08)
  - [x] Add environment variables OPENROUTER_API_KEY, OPENROUTER_API_BASE_URL, USE_OPENROUTER
  - [x] Update agent initialization to switch between OpenAI and OpenRouter
  - [x] Update documentation and .env.example
  - [x] Add unit tests for OpenRouter configuration logic
  - [x] Verify correct API key and base URL selection
  - [x] Handle edge and failure cases
  - [x] Archived implementation plan to ARCHIVED_PLANS.md (2025-04-09)

- [ ] Add detailed logging for Asana task fetching and RetryError diagnostics
  - [ ] Log request parameters before API calls
  - [ ] Log full error details and request parameters on API failure
  - [ ] Log error response content if available

- [-] Implement unit tests for all components (pytest added as a dev dependency, tests for RAG system and agent.py added)
  - [x] Add a true unit test for `AsanaClient.get_users` that mocks only the underlying Asana API calls
  - [ ] List other components missing unit tests right here below

## Completed

- [x] Improve RAG diagnostics and CLI output
- [x] Fix `rag-info` output to show task titles and embedding info instead of "No title (No embedding)".
- [x] Fix `reindex-asana` to fetch tasks per workspace, iterating over assignees and including unassigned tasks, compatible with recent Asana API changes (2025-04-06)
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
