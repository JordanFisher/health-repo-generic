"""Task entity for Health-Repo.

Tasks are concrete work items that advance goals. Unlike goals (which are
persistent strategic objectives), tasks have clear deliverables and end states.

Examples:
- Goal: "Achieve 1000x production by 2030" (strategic)
- Task: "Write FEOL Process Integration proposal" (concrete deliverable)
"""

from enum import Enum

from pydantic import BaseModel, Field

from lib.entities.base import BaseEntity


class TaskStatus(str, Enum):
    PENDING = "pending"  # Not started
    IN_PROGRESS = "in_progress"  # Actively being worked on
    BLOCKED = "blocked"  # Waiting on something
    COMPLETED = "completed"  # Done
    CANCELLED = "cancelled"  # No longer needed


class TaskPriority(str, Enum):
    """Task priority levels.

    P0: Critical blocker - must be done immediately
    P1: High priority - do this week
    P2: Medium priority - do this month
    P3: Low priority - do when time allows
    """

    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class TaskLinks(BaseModel):
    """Strongly-typed links for tasks."""

    blocked_by: list[str] = Field(default_factory=list)  # Task IDs that must complete first
    blocks: list[str] = Field(default_factory=list)  # Task IDs waiting on this
    related_insights: list[str] = Field(default_factory=list)
    related_questions: list[str] = Field(default_factory=list)


class Task(BaseEntity):
    """A concrete work item that advances a goal.

    Tasks differ from goals:
    - Tasks have clear deliverables (what "done" looks like)
    - Tasks have expected completion criteria
    - Tasks are typically completed in a single session or a few sessions
    - Tasks can be assigned and tracked more granularly
    """

    title: str
    description: str

    # Relationships
    goal_id: str | None = None  # Which goal this task advances
    proposal_id: str | None = None  # Related proposal (if any)
    parent_task_id: str | None = None  # For subtasks

    # Status and priority
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.P2
    blocking_reason: str | None = None

    # Completion tracking
    deliverable: str  # What "done" looks like - REQUIRED
    completed_at: str | None = None  # ISO timestamp when completed
    completion_notes: str | None = None  # What was actually done

    # Typed links
    typed_links: TaskLinks = Field(default_factory=TaskLinks)

    def block(self, reason: str) -> None:
        """Block this task with a reason."""
        self.status = TaskStatus.BLOCKED
        self.blocking_reason = reason
        self.touch()

    def unblock(self) -> None:
        """Unblock this task."""
        self.status = TaskStatus.PENDING
        self.blocking_reason = None
        self.touch()

    def start(self) -> None:
        """Mark task as in progress."""
        self.status = TaskStatus.IN_PROGRESS
        self.touch()

    def complete(self, notes: str | None = None) -> None:
        """Mark task as completed."""
        from datetime import UTC, datetime

        self.status = TaskStatus.COMPLETED
        self.completed_at = datetime.now(UTC).isoformat()
        if notes:
            self.completion_notes = notes
        self.touch()

    def cancel(self, reason: str | None = None) -> None:
        """Cancel this task."""
        self.status = TaskStatus.CANCELLED
        if reason:
            self.completion_notes = f"Cancelled: {reason}"
        self.touch()
