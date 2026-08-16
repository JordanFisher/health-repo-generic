"""Review entity for tracking document reviews."""

from enum import Enum

from pydantic import Field

from lib.entities.base import BaseEntity
from lib.entities.document_metadata import ReviewVerdict


class ReviewType(str, Enum):
    """Type of review performed."""

    SECOND_OPINION = "second_opinion"  # External LLM critique
    SELF_CRITIQUE = "self_critique"  # Self-review
    PEER_REVIEW = "peer_review"  # Another agent's review
    HUMAN_REVIEW = "human_review"  # Human review


class Review(BaseEntity):
    """
    A review of a document (proposal, brainstorm, etc.).

    Stored as <id>_review.md in the parent's reviews/ directory.
    """

    # What was reviewed
    source_document: str = Field(description="Path to the document being reviewed")
    source_entity_id: str | None = Field(
        None, description="ID of the entity being reviewed (proposal, brainstorm, etc.)"
    )

    # Review metadata
    review_type: ReviewType
    model: str | None = Field(
        None, description="Model used for the review (use api_config for model names)"
    )
    pass_number: int = Field(ge=1, description="Sequential review pass number for this document")

    # Results
    verdict: ReviewVerdict | None = None
    summary: str | None = Field(None, description="Brief summary of the review findings")
    document_path: str = Field(description="Path to the review output file")
