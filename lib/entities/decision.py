"""Decision entity for Health-Repo."""

from enum import Enum

from pydantic import BaseModel, Field

from lib.entities.base import BaseEntity


class Reversibility(str, Enum):
    IRREVERSIBLE = "irreversible"
    COSTLY = "costly"
    EASY = "easy"


class Alternative(BaseModel):
    """An alternative that was considered but rejected."""

    option: str
    reason_rejected: str


class Decision(BaseEntity):
    """A logged decision with rationale."""

    decision: str
    rationale: str
    alternatives_considered: list[Alternative] = Field(default_factory=list)
    implications: list[str] = Field(default_factory=list)
    reversibility: Reversibility = Reversibility.COSTLY
    related_goals: list[str] = Field(default_factory=list)
    related_insights: list[str] = Field(default_factory=list)
