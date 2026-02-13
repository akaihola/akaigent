# Plan: Disk-Based Embedding Cache for Akaigent

## Overview

Cache embeddings on disk to avoid recomputation, keyed by normalized task text content (task name + description). This improves performance and reduces API calls.

---

## 1. Cache Design

- **Location:** `./embedding_cache/` (configurable via `RagSystem` parameter)
- **Key:** SHA256 hash of normalized embedding input string
- **Normalization:**
  - Strip leading/trailing whitespace
  - Convert to lowercase
  - Collapse multiple spaces and newlines into a single space
- **Storage:**
  - Each embedding saved as a `.npy` file (NumPy array of floats)
  - Filename: `<hash>.npy`
- **Behavior:**
  - On embedding request:
    - Normalize input
    - Hash it
    - If cache file exists, load and return embedding
    - Else, generate embedding, save to cache, return

---

## 2. Integration

- Extend `RagSystem.__init__()` to accept `cache_path: str | None = None`
- Default `cache_path` to `./embedding_cache` if not provided
- Create cache directory if missing during initialization
- Modify `get_embedding()`:
  - Before API call, check cache
  - After API call, save embedding to cache

---

## 3. Implementation Details

- Use `hashlib.sha256` for hashing normalized text
- Use `numpy.save()` and `numpy.load()` for serialization
- Wrap file I/O in async-friendly way if needed (e.g., `asyncio.to_thread`)
- Add error handling for corrupted cache files (delete and regenerate)
- Log cache hits and misses for observability

---

## 4. Testing

- Unit tests in `/src/akaigent/tests/agent_tools/asana/test_rag_cache.py`:
  - **Cache hit:** embedding is loaded from disk, API not called
  - **Cache miss:** embedding is generated and saved
  - **Corrupted cache:** file is ignored/deleted, embedding regenerated
  - **Permission errors:** handled gracefully
- Tests should mock OpenAI API calls to avoid real requests
- Run `./run-tests.sh` to verify

---

## 5. Documentation

- Update `README.md` to describe caching behavior and configuration
- Add detailed docstrings to new methods
- Comment non-obvious code, especially normalization and hashing logic

---

## 6. Mermaid Diagram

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

---

## 7. Task Tracking

See `TASK.md` under "In Progress" for subtasks and progress tracking.