#!/usr/bin/env bash

errors=0

VIRTUAL_ENV=
UV_PYTHON=.venv
uv venv
uv pip install -q .[dev]
uv run akaigent -n List incomplete tasks related to KeePassXC || errors=$?
#uv run akaigent Show the description of the Chromium one || errors=$?

exit $errors
