#!/usr/bin/env bash

errors=0

VIRTUAL_ENV=
UV_PYTHON=.venv
uv venv
uv pip install -q -r requirements.txt
uv run agent.py || errors=$?

exit $errors
