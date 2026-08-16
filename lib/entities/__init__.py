"""Entity models for Health-Repo."""

from lib.entities.base import BaseEntity, Provenance
from lib.entities.brainstorm import Brainstorm, BrainstormStatus
from lib.entities.decision import Alternative, Decision, Reversibility
from lib.entities.document_metadata import (
    DocProvenance,
    DocType,
    DocumentMetadata,
    ReviewerType,
    ReviewPass,
    ReviewVerdict,
)
from lib.entities.file_header import FilePurpose
from lib.entities.goal import Goal, GoalLinks, GoalStatus
from lib.entities.goal_proposal import GoalProposal, ProposalStatus
from lib.entities.insight import Insight
from lib.entities.proposal import Proposal
from lib.entities.proposal import ProposalStatus as DocumentProposalStatus
from lib.entities.question import Question, QuestionStatus
from lib.entities.review import Review, ReviewType
from lib.entities.tag import Tag

__all__ = [
    "BaseEntity",
    "Provenance",
    "Goal",
    "GoalLinks",
    "GoalStatus",
    "Insight",
    "Decision",
    "Alternative",
    "Reversibility",
    "Question",
    "QuestionStatus",
    "Tag",
    "FilePurpose",
    "Brainstorm",
    "BrainstormStatus",
    "Proposal",
    "DocumentProposalStatus",
    "GoalProposal",
    "ProposalStatus",
    # Review entity
    "Review",
    "ReviewType",
    # Document metadata (for .meta.yaml files)
    "DocumentMetadata",
    "DocType",
    "DocProvenance",
    "ReviewPass",
    "ReviewerType",
    "ReviewVerdict",
]
