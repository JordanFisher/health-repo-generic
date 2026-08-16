"""Base entity classes for Health-Repo."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from lib.id import generate_id


class Provenance(BaseModel):
    """Tracks origin of an entity."""

    conversation_id: str
    context_summary: str  # 1-2 sentence summary
    full_log_path: str  # Path to detailed conversation log


class BaseEntity(BaseModel):
    """Base class for all tracked entities."""

    id: str = Field(default_factory=generate_id)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    tags: list[str] = Field(default_factory=list)  # Tag IDs
    confidence: int = Field(ge=0, le=9, default=5)  # 0=speculative, 9=proven
    provenance: Provenance | None = None
    provenance_why: str | None = None  # Why is this entity being created right now?
    links: list[str] = Field(default_factory=list)  # Arbitrary cross-refs (entity IDs)

    # Human review tracking
    needs_human_review: bool = False
    needs_human_review_overview: str | None = None  # What the agent needs from the human
    last_human_viewed_at: datetime | None = None  # When human last looked at this item

    def touch(self) -> None:
        """Update the updated_at timestamp."""
        self.updated_at = datetime.now(UTC)

    def request_human_review(self, overview: str) -> None:
        """Mark this entity as needing human review with context."""
        self.needs_human_review = True
        self.needs_human_review_overview = overview
        self.touch()

    def clear_human_review(self) -> None:
        """Mark human review as complete."""
        self.needs_human_review = False
        self.needs_human_review_overview = None
        self.touch()

    def mark_human_viewed(self) -> None:
        """Record that a human has viewed this item."""
        self.last_human_viewed_at = datetime.now(UTC)
        self.touch()

    def was_previously_viewed(self) -> bool:
        """Check if human has previously viewed this item."""
        return self.last_human_viewed_at is not None
