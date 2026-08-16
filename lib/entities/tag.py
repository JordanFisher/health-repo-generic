"""Tag entity for Health-Repo."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from lib.id import generate_id


class Tag(BaseModel):
    """A canonical tag for categorization."""

    id: str = Field(default_factory=generate_id)
    name: str
    description: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
