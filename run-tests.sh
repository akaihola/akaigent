#!/usr/bin/env bash

errors=0

VIRTUAL_ENV=
UV_PYTHON=.venv
uv venv
uv pip install -q .

# Run pytest tests
echo "Running pytest tests..."
uv run pytest -xvs || errors=$?

# Run application tests
echo "Running application tests..."
uv run akaigent List incomplete tasks related to KeePassXC || errors=$?
#uv run akaigent Show the description of the Chromium one || errors=$?

exit $errors
