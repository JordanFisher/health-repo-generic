"""Goal proposal entity for Health-Repo."""

from enum import Enum

from pydantic import Field

from lib.entities.base import BaseEntity


class ProposalStatus(str, Enum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    DEFERRED = "deferred"


class GoalProposal(BaseEntity):
    """
    A proposal for a new goal to be added to the hierarchy.

    Used to track suggestions for new goals before they are
    formally accepted and created.
    """

    title: str
    description: str
    proposed_parent_id: str | None = None  # Proposed parent goal
    proposed_priority: int = Field(ge=1, le=5, default=3)
    status: ProposalStatus = ProposalStatus.PROPOSED

    # Rationale
    rationale: str  # Why this goal should exist
    source_context: str  # Where this idea came from

    # Links
    related_goals: list[str] = Field(default_factory=list)
    related_insights: list[str] = Field(default_factory=list)
    related_questions: list[str] = Field(default_factory=list)

    # Outcome
    rejection_reason: str | None = None
    deferred_reason: str | None = None
    created_goal_id: str | None = None  # If accepted, the ID of created goal

    def accept(self, created_goal_id: str) -> None:
        """Accept the proposal and record the created goal."""
        self.status = ProposalStatus.ACCEPTED
        self.created_goal_id = created_goal_id
        self.touch()

    def reject(self, reason: str) -> None:
        """Reject the proposal."""
        self.status = ProposalStatus.REJECTED
        self.rejection_reason = reason
        self.touch()

    def defer(self, reason: str) -> None:
        """Defer the proposal."""
        self.status = ProposalStatus.DEFERRED
        self.deferred_reason = reason
        self.touch()
