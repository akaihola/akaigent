# Akaigent Project Tasks

This file tracks all tasks, both comoapleted and pending, for the Akaigent project.

## Active Tasks

- [x] Create PLANNING.md (2025-04-04)
- [x] Create TASK.md (2025-04-04)
- [-] Implement unit tests for all components (pytest added as a dev dependency, tests for RAG system and agent.py added)
- [ ] Add support for task comments
- [ ] Implement batch processing for large workspaces
- [ ] Add support for custom fields in Asana tasks
- [x] Add a subcommand for inspecting the content of the RAG system
- [x] Bug: Now the `rag_info` functionality is run when `akaigent` is invoked. The `akaigent rag-info` command is not recognized. Also I want a `prompt` subcommand which runs `handle_query()`, and if the first positional argument is not recoginzed as a subcommand, assume `prompt` and pass all positional arguments as the prompt.
- [ ] Create a web interface for the agent
- [ ] Add support for task attachments
- [ ] Implement hybrid search (keyword + semantic)
- [ ] Add support for more embedding models
- [x] Refactor CLI to support `-n` for new prompt without history (2025-04-06)
  - [x] Refactor CLI `prompt` command to accept `--new` / `-n` and `--model` options
  - [x] Update `handle_query()` to accept `query`, `new_prompt`, and `model_name` arguments
  - [x] Refactor `async_main()` to accept these parameters, remove argparse
  - [x] Replace internal references to use passed parameters
  - [x] Test `akaigent prompt -n "hello"` starts fresh prompt
  - [x] Test `akaigent prompt "hello"` includes history
  - [x] Test `akaigent prompt --model openai:gpt-4o "hello"` uses specified model

## Completed Tasks

- [x] Initial project setup
- [x] Implement Asana client
- [x] Implement RAG system
- [x] Implement agent tools
- [x] Implement conversation history

## Discovered During Work

*Tasks discovered during development will be added here.*

## Backlog

- [ ] Email notifications for task updates
- [ ] Signal/Telegram/WhatsApp integration
- [ ] Team management features
- [ ] Performance optimizations
- [ ] Caching frequently accessed data
- [ ] Incremental updates to RAG system