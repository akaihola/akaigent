# Plan: Integrate `inspect_chromadb.py` as CLI Subcommand

## Overview
Refactor the standalone `inspect_chromadb.py` script by moving it into the source tree and exposing its functionality as a CLI subcommand. This will improve maintainability, usability, and adherence to project structure.

---

## Steps

### 1. Relocate and Refactor Script
- Move `inspect_chromadb.py` to `src/akaigent/tools/inspect_chromadb.py`
- Rename `main()` to `inspect_chromadb()`
- Add a Sphinx-style docstring
- Hardcode the database path as `'./asana_rag_db'`

---

### 2. CLI Integration
- In `src/akaigent/cli.py`, add a new Typer command:

```python
@app.command()
def inspect_chromadb_cmd():
    """Inspect contents of the ChromaDB 'asana_tasks' collection."""
    from akaigent.tools.inspect_chromadb import inspect_chromadb
    inspect_chromadb()
```

- This exposes the command as:

```bash
python -m akaigent.cli inspect-chromadb-cmd
```

---

### 3. Testing
- Add tests in `src/akaigent/tests/test_cli.py` or a new test file
- Mock ChromaDB client to avoid real DB dependency
- Cover:
  - Normal output
  - Empty collection
  - Error handling

---

### 4. Documentation
- Update `README.md` with usage instructions for the new subcommand

---

## Mermaid Diagram

```mermaid
flowchart TD
    A[Move inspect_chromadb.py to src/akaigent/tools/] --> B[Refactor main() to inspect_chromadb()]
    B --> C[Import inspect_chromadb in cli.py]
    C --> D[Add @app.command() 'inspect-chromadb-cmd']
    D --> E[Add tests for CLI subcommand]
    E --> F[Update README.md]
```

---

## Notes
- The database path will remain hardcoded.
- The CLI will gain a new subcommand `inspect-chromadb-cmd`.
- The code will be modular, testable, and documented.