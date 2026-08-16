"""Proposal entity for Health-Repo."""

from enum import Enum

from pydantic import Field

from lib.entities.base import BaseEntity


class ProposalStatus(str, Enum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class Proposal(BaseEntity):
    """
    A concrete, detailed proposal for achieving a goal.

    Unlike brainstorming (which explores broadly), proposals are
    specific implementation plans.
    """

    title: str
    description: str  # Brief summary
    goal_id: str  # The goal this proposal addresses
    document_path: str  # Path to full proposal document
    status: ProposalStatus = ProposalStatus.DRAFT

    # What informed this proposal
    source_brainstorms: list[str] = Field(default_factory=list)  # Brainstorm IDs
    source_insights: list[str] = Field(default_factory=list)  # Insight IDs
    references: list[str] = Field(default_factory=list)  # External references

    # Critique tracking
    critiques_received: list[str] = Field(default_factory=list)  # Decision/Insight IDs
    second_opinions: list[str] = Field(default_factory=list)  # Paths to second opinion logs

    # If this proposal hit a hard problem requiring sub-brainstorming
    blocking_brainstorms: list[str] = Field(default_factory=list)  # Brainstorm IDs

    # Parent/child relationship for sub-proposals
    parent_proposal_id: str | None = None  # If this is a sub-proposal, ID of parent
    child_proposal_ids: list[str] = Field(default_factory=list)  # IDs of sub-proposals

    # Outcome
    rejection_reason: str | None = None
    superseded_by: str | None = None  # Proposal ID if superseded

    def submit_for_review(self) -> None:
        """Submit proposal for review."""
        self.status = ProposalStatus.IN_REVIEW
        self.touch()

    def accept(self) -> None:
        """Mark proposal as accepted."""
        self.status = ProposalStatus.ACCEPTED
        self.touch()

    def reject(self, reason: str) -> None:
        """Reject the proposal."""
        self.status = ProposalStatus.REJECTED
        self.rejection_reason = reason
        self.touch()

    def supersede(self, new_proposal_id: str) -> None:
        """Mark as superseded by another proposal."""
        self.status = ProposalStatus.SUPERSEDED
        self.superseded_by = new_proposal_id
        self.touch()
