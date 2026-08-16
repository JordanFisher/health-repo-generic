"""Running Note entity for ongoing themed conversations.

Running Notes track themed, ongoing discussions that evolve over time.
Each running note has:
- history.md: Timestamped entries tracking the evolution
- current_state.md: Current conclusions and recommendations

Examples: heart-health, pcsk9i, gut-health, supplement-stack
"""

from datetime import datetime
from enum import Enum

from pydantic import Field

from .base import BaseEntity


class RunningNoteStatus(str, Enum):
    """Status of a running note."""

    ACTIVE = "active"
    PAUSED = "paused"
    RESOLVED = "resolved"


class RunningNote(BaseEntity):
    """A running note tracks ongoing themed conversations."""

    title: str
    semantic_name: str  # e.g., "heart_health", "pcsk9i"
    description: str
    status: RunningNoteStatus = RunningNoteStatus.ACTIVE

    # Paths
    directory_path: str
    history_path: str
    current_state_path: str

    # Summary for CLAUDE.md (auto-generated)
    summary: str = ""

    # Relationships
    related_goals: list[str] = Field(default_factory=list)
    related_proposals: list[str] = Field(default_factory=list)

    # Entry tracking
    entry_count: int = 0
    last_entry_at: datetime | None = None


class RunningNoteEntry:
    """A single entry in a running note's history."""

    timestamp: datetime
    entry_type: str  # "discussion", "insight", "decision", "research", "update"
    content: str
    related_entities: list[str] = Field(default_factory=list)
