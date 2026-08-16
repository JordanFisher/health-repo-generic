"""Brainstorm entity for Health-Repo."""

from enum import Enum

from pydantic import Field

from lib.entities.base import BaseEntity


class BrainstormStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class Brainstorm(BaseEntity):
    """
    A brainstorming session exploring a problem space.

    Creates a directory for brainstorming artifacts and links to a goal.
    """

    title: str
    description: str
    goal_id: str  # The goal this brainstorm is exploring
    directory_path: str  # Path to brainstorm directory (relative to repo root)
    status: BrainstormStatus = BrainstormStatus.ACTIVE

    # Subagent workflow fields (optional for backwards compat)
    query: str | None = None  # The problem/question being explored
    context: str | None = None  # Background context for the problem
    scratchpad_path: str | None = None  # Path to scratchpad.md for working notes
    summary: str | None = None  # Final summary of brainstorm findings
    key_ideas: list[str] = Field(default_factory=list)  # Generated ideas (text summaries)

    # Track what was explored
    ideas_explored: list[str] = Field(default_factory=list)  # Brief summaries
    key_insights: list[str] = Field(default_factory=list)  # Insight IDs discovered
    documents_created: list[str] = Field(default_factory=list)  # Paths to brainstorm docs

    # If this brainstorm spawned sub-brainstorms or proposals
    child_brainstorms: list[str] = Field(default_factory=list)  # Brainstorm IDs
    resulting_proposals: list[str] = Field(default_factory=list)  # Proposal IDs

    # Where this came from (if nested)
    parent_proposal_id: str | None = None  # If spawned from a proposal
    proposal_id: str | None = None  # Related proposal this brainstorm supports

    def complete(self) -> None:
        """Mark brainstorm as completed."""
        self.status = BrainstormStatus.COMPLETED
        self.touch()

    def archive(self) -> None:
        """Archive the brainstorm."""
        self.status = BrainstormStatus.ARCHIVED
        self.touch()
