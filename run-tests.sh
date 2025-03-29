#!/usr/bin/env bash

errors=0

VIRTUAL_ENV=
UV_PYTHON=.venv
uv venv
uv pip install -q .[dev]
uv run akaigent List my incomplete tasks in the IT project || errors=$?

exit $errors
