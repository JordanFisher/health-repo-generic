"""Document metadata for .meta.yaml files.

This is separate from the entity system - these are metadata files
that live alongside documents in the filesystem.

SCHEMA MIGRATION POLICY:
========================
When modifying DocumentMetadata schema (adding/removing/renaming fields):

1. Update the migrate_meta.py script to handle the old -> new conversion
2. Run `uv run python scripts/migrate_meta.py --check` to find affected files
3. Run `uv run python scripts/migrate_meta.py --migrate` to update all files
4. The pre-commit hook will block commits if any metadata fails to load

This ensures all .meta.yaml files always conform to the current schema.
Never leave legacy formats around - always forward-port.
"""

from datetime import UTC, datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class DocType(str, Enum):
    """Types of documents in the repo."""

    BRAINSTORM = "brainstorm"
    PROPOSAL = "proposal"
    CRITIQUE = "critique"
    EXTERNAL = "external"
    NOTE = "note"
    SIM_OUTPUT = "sim_output"
    REFERENCE = "reference"
    RESEARCH = "research"  # Deep research report
    DISCUSSION = "discussion"  # Running notes, ongoing discussions


class DocProvenance(str, Enum):
    """How this document came to exist."""

    BRAINSTORM = "brainstorm"  # Created during brainstorming
    PROPOSAL = "proposal"  # Created as part of a proposal
    RESEARCH = "research"  # Created during research
    CRITIQUE = "critique"  # Output of critique process
    SECOND_OPINION = "second_opinion"  # Output of second opinion
    DOWNLOAD = "download"  # Downloaded from external source
    MANUAL = "manual"  # Manually created
    DISCUSSION = "discussion"  # Running note for ongoing discussions


class ReviewerType(str, Enum):
    """Who performed a review pass."""

    SELF = "self"  # Self-critique by creating agent
    CRITIQUE = "critique"  # Critique skill
    SECOND_OPINION = "second_opinion"  # Second opinion skill
    HUMAN = "human"  # Human reviewer


class ReviewVerdict(str, Enum):
    """Verdict from a review pass.

    Verdicts in order of "readiness to proceed":
    - VIABLE: No blocking issues, ready to implement or has been validated
    - READY_FOR_PHASE0: Logic is sound, proceed to experimental validation
    - AXIOM_CONDITIONAL: Would be viable IF stated axioms hold; concerns about axioms noted
    - NEEDS_WORK: Has fixable issues that should be addressed before proceeding
    - FUNDAMENTALLY_FLAWED: Core approach won't work, needs rethink
    - PROMISING: Early stage, shows potential but incomplete
    - UNCLEAR: Not enough information to assess
    """

    VIABLE = "viable"
    READY_FOR_PHASE0 = "ready_for_phase0"  # Logic sound, needs experimental validation
    AXIOM_CONDITIONAL = "axiom_conditional"  # Viable IF axioms hold, concerns noted
    NEEDS_WORK = "needs_work"
    FUNDAMENTALLY_FLAWED = "fundamentally_flawed"
    PROMISING = "promising"
    UNCLEAR = "unclear"


class ReviewPass(BaseModel):
    """Record of one review pass on a document."""

    pass_number: int = Field(ge=1, description="Sequential pass number")
    reviewer: ReviewerType
    model: str | None = None  # Model name (use api_config for values)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    result_file: str  # Path to critique output (relative to document)
    verdict: ReviewVerdict | None = None
    summary: str | None = None  # Brief summary of the review


class DocumentMetadata(BaseModel):
    """
    Metadata for any document in the repo.

    Stored as .meta.yaml alongside the document.
    Example: proposal.md has proposal.meta.yaml
    """

    # Timestamps
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    downloaded_at: datetime | None = None  # For external docs

    # Classification
    tags: list[str] = Field(default_factory=list)
    doc_type: DocType

    # Provenance
    provenance: DocProvenance
    provenance_why: str = Field(
        description="Why was this document created? What question/goal does it address?"
    )
    source_document: str | None = None  # For critiques: path to source doc

    # External source info
    source_url: str | None = None  # For downloaded docs
    source_title: str | None = None  # Original title from source

    # Proposal hierarchy (for proposals only)
    parent_proposal_id: str | None = Field(
        default=None,
        description="ID of parent proposal for sub-proposals. Used by pre-commit hooks.",
    )

    # Search/discovery - for LLM-based file finding
    search_index: list[str] = Field(
        default_factory=list,
        description="Phrases an LLM would match when searching for this document",
    )
    summary: str = Field(
        description="LONG summary: the key takeaways you'd retain if you'd read the file, "
        "so you mostly DON'T need to open it unless you need full detail. Substantive claims, not a description."
    )
    summary_short: str = Field(
        default="",
        description="SHORT summary: one line — just enough to decide whether to open the file (a teaser/pointer).",
    )

    # CLAUDE.md inclusion: how this file appears in the generated CLAUDE.md.
    #   full  = inline the document body (minus this header)
    #   long  = inline the `summary` (key takeaways)
    #   short = inline the `summary_short` (one-line index entry)
    #   none  = omit from CLAUDE.md (discoverable via local_search only)
    claude_md: Literal["full", "long", "short", "none"] = Field(
        default="none",
        description="How to include this file in the generated CLAUDE.md: full | long | short | none. "
        "(Equivalent to the 'claude' entry of `bundles`.)",
    )

    # Named context bundles this file belongs to, beyond CLAUDE.md.
    # Maps bundle-name -> tier (full | long | short). e.g. {"review": "full"} pulls the
    # file into the tri-review patient bundle. The assembler (lib/context_assembler.py)
    # builds any named bundle from these; "claude" is sourced from `claude_md` above.
    bundles: dict[str, str] = Field(
        default_factory=dict,
        description="bundle-name -> tier (full|long|short) for non-CLAUDE contexts, e.g. {'review':'full'}.",
    )

    # Sync coupling: paths that should be updated in the same commit as this file.
    # Pre-commit hook WARNS (non-blocking) if this file changes but a partner doesn't.
    # Bidirectional: declaring A->B also makes changing B without A warn.
    sync_with: list[str] = Field(
        default_factory=list,
        description="Paths coupled to this file; changing one without the others triggers a (warn-only) hook.",
    )

    # Review tracking
    review_passes: list[ReviewPass] = Field(default_factory=list)

    # Cross-references (paths to related documents)
    references: list[str] = Field(
        default_factory=list, description="Paths to documents this one references"
    )
    referenced_by: list[str] = Field(
        default_factory=list, description="Paths to documents that reference this one"
    )

    # Content hash for staleness detection
    content_hash: str | None = Field(
        default=None,
        description="SHA256 hash of source document content. Used to detect when metadata is stale.",
    )

    def touch(self) -> None:
        """Update the updated_at timestamp."""
        self.updated_at = datetime.now(UTC)

    def add_review_pass(
        self,
        reviewer: ReviewerType,
        result_file: str,
        model: str | None = None,
        verdict: ReviewVerdict | None = None,
        summary: str | None = None,
    ) -> ReviewPass:
        """Add a new review pass and return it."""
        pass_number = len(self.review_passes) + 1
        review = ReviewPass(
            pass_number=pass_number,
            reviewer=reviewer,
            model=model,
            result_file=result_file,
            verdict=verdict,
            summary=summary,
        )
        self.review_passes.append(review)
        self.touch()
        return review

    def get_latest_verdict(self) -> ReviewVerdict | None:
        """Get the verdict from the most recent review pass."""
        if not self.review_passes:
            return None
        return self.review_passes[-1].verdict

    def review_count(self) -> int:
        """Get total number of review passes."""
        return len(self.review_passes)

    def needs_more_reviews(self, minimum: int = 3) -> bool:
        """Check if document needs more review passes."""
        return self.review_count() < minimum
