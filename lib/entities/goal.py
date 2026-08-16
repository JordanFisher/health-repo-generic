"""Goal entity for Health-Repo."""

from enum import Enum

from pydantic import BaseModel, Field

from lib.entities.base import BaseEntity


class GoalStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    AUTO_ENGAGED = "auto_engaged"  # Agent autonomously working on this (lower priority than ACTIVE)
    NEEDS_HUMAN = "needs_human"  # Blocked waiting for human input/review


class GoalLinks(BaseModel):
    """Strongly-typed links for goals."""

    blocks: list[str] = Field(default_factory=list)  # Goal IDs this blocks
    blocked_by: list[str] = Field(default_factory=list)  # Goal IDs blocking this
    related_insights: list[str] = Field(default_factory=list)
    related_decisions: list[str] = Field(default_factory=list)
    related_questions: list[str] = Field(default_factory=list)


class Goal(BaseEntity):
    """A goal in the hierarchy."""

    title: str
    description: str
    parent_id: str | None = None  # None = top-level goal
    status: GoalStatus = GoalStatus.ACTIVE
    priority: int = Field(ge=1, le=5, default=3)  # 1 = highest
    blocking_reason: str | None = None
    typed_links: GoalLinks = Field(default_factory=GoalLinks)

    def block(self, reason: str) -> None:
        """Block this goal with a reason."""
        self.status = GoalStatus.BLOCKED
        self.blocking_reason = reason
        self.touch()

    def unblock(self) -> None:
        """Unblock this goal."""
        self.status = GoalStatus.ACTIVE
        self.blocking_reason = None
        self.touch()

    def complete(self) -> None:
        """Mark goal as completed."""
        self.status = GoalStatus.COMPLETED
        self.touch()

    def pause(self) -> None:
        """Pause this goal."""
        self.status = GoalStatus.PAUSED
        self.touch()
