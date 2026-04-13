"""Models for Plane API."""

from dataclasses import dataclass
from typing import Any


@dataclass
class WorkItem:
    """Plane work item."""

    id: str
    name: str
    state: dict
    priority: str | None
    assignees: list[dict]
    start_date: str | None
    target_date: str | None
    completed_at: str | None
    sequence_id: int | None
    project_id: str


@dataclass
class Project:
    """Plane project."""

    id: str
    name: str
    identifier: str | None
