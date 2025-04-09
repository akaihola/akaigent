from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class AsanaTask:
    """Representation of an Asana task with essential fields."""

    gid: str
    name: str
    notes: str
    completed: bool
    due_on: str | None = None
    assignee: dict[str, Any] | None = None
    workspace: dict[str, str] | None = None
    projects: list[dict[str, str]] | None = None
    created_at: str | None = None
    modified_at: str | None = None
