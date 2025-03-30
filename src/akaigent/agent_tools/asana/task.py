from __future__ import annotations

from typing import Optional, Dict, Any, List

from dataclasses import dataclass


@dataclass
class AsanaTask:
    """Representation of an Asana task with essential fields."""

    gid: str
    name: str
    notes: str
    completed: bool
    due_on: Optional[str] = None
    assignee: Optional[Dict[str, Any]] = None
    workspace: Optional[Dict[str, str]] = None
    projects: Optional[List[Dict[str, str]]] = None
    created_at: Optional[str] = None
    modified_at: Optional[str] = None
