"""Insight entity for Health-Repo."""

from pydantic import Field

from lib.entities.base import BaseEntity


class Insight(BaseEntity):
    """A captured realization or learning."""

    content: str
    related_goals: list[str] = Field(default_factory=list)
    related_questions: list[str] = Field(default_factory=list)
