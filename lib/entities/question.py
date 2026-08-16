"""Question entity for Health-Repo."""

from enum import Enum

from pydantic import Field

from lib.entities.base import BaseEntity


class QuestionStatus(str, Enum):
    OPEN = "open"
    ANSWERED = "answered"
    DEFERRED = "deferred"
    OBSOLETE = "obsolete"


class Question(BaseEntity):
    """An open question to be resolved."""

    question: str
    status: QuestionStatus = QuestionStatus.OPEN
    priority: int = Field(ge=1, le=5, default=3)
    answer_ref: str | None = None  # Entity ID of answer (insight/decision)
    deferred_reason: str | None = None

    def answer(self, answer_entity_id: str) -> None:
        """Mark as answered with reference to answer entity."""
        self.status = QuestionStatus.ANSWERED
        self.answer_ref = answer_entity_id
        self.touch()

    def defer(self, reason: str) -> None:
        """Defer the question."""
        self.status = QuestionStatus.DEFERRED
        self.deferred_reason = reason
        self.touch()

    def mark_obsolete(self) -> None:
        """Mark question as obsolete."""
        self.status = QuestionStatus.OBSOLETE
        self.touch()
