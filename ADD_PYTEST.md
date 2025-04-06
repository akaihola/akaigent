# Plan: Add pytest as a development dependency

1.  Add `pytest` to the `dev` dependency group in `pyproject.toml`. This will ensure that `pytest` is installed when development dependencies are installed.
2.  Update `TASK.md` to reflect that `pytest` has been added in the `dev` dependency group.

**Important:** Remember to remove `ADD_PYTEST.md` once the bugfix has been verified.