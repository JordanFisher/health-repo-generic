"""File purpose header for non-code files."""

from pydantic import BaseModel, Field


class FilePurpose(BaseModel):
    """
    Standard header for non-code files.
    Rendered as YAML front matter.
    """

    purpose: str
    related_goals: list[str] = Field(default_factory=list)  # Goal IDs
    related_entities: list[str] = Field(default_factory=list)  # Any entity IDs
    owner: str | None = None  # Who's responsible
    status: str | None = None  # e.g., "draft", "active", "archived"
