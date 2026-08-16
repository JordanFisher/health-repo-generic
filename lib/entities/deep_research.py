"""Deep Research entity for Health-Repo.

A deep research session is an autonomous web research task that produces
a final report with references, images, and concrete findings.
"""

from enum import Enum

from pydantic import Field

from lib.entities.base import BaseEntity


class DeepResearchStatus(str, Enum):
    """Status of a deep research session."""

    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class ImageReference(BaseEntity):
    """Reference to an image found during research."""

    url: str  # Original URL where image was found
    source_url: str  # Page URL where image was discovered
    local_path: str | None = None  # Path in references/ folder if downloaded
    description: str | None = None  # Description of what the image shows
    promoted: bool = False  # Whether included in final report
    promoted_path: str | None = None  # Path in report directory if promoted


class DeepResearch(BaseEntity):
    """
    A deep research session that explores a topic via web research.

    Unlike brainstorms (which are creative exploration) or proposals (which
    are concrete plans), deep research is about gathering external information:
    papers, pricing, experimental data, vendor specs, etc.
    """

    title: str  # Descriptive title for the research
    semantic_name: str  # Short name with underscores (e.g., "magnesium_forms_sleep")
    query: str  # The research question or problem to investigate
    context: str  # Background context for the research

    # Directory and file paths
    directory_path: str  # Path to deep-research/<id>-<semantic_name>/
    report_path: str | None = None  # Path to report.md when complete
    scratchpad_path: str  # Path to scratchpad.md

    # Status
    status: DeepResearchStatus = DeepResearchStatus.IN_PROGRESS

    # Links to related entities (all optional)
    goal_id: str | None = None
    proposal_id: str | None = None
    brainstorm_id: str | None = None

    # Research summary (populated when complete)
    summary: str | None = None  # TLDR summary
    key_findings: list[str] = Field(default_factory=list)

    # References collected
    references: list[str] = Field(default_factory=list)  # Paths to downloaded refs
    image_references: list[ImageReference] = Field(default_factory=list)

    def complete(self, summary: str, key_findings: list[str] | None = None) -> None:
        """Mark research as complete with summary."""
        self.status = DeepResearchStatus.COMPLETED
        self.summary = summary
        if key_findings:
            self.key_findings = key_findings
        self.touch()

    def fail(self, reason: str) -> None:
        """Mark research as failed."""
        self.status = DeepResearchStatus.FAILED
        self.summary = f"FAILED: {reason}"
        self.touch()

    def add_reference(self, path: str) -> None:
        """Add a reference path."""
        if path not in self.references:
            self.references.append(path)
            self.touch()

    def add_image_reference(
        self,
        url: str,
        source_url: str,
        local_path: str | None = None,
        description: str | None = None,
    ) -> ImageReference:
        """Add an image reference."""
        img_ref = ImageReference(
            url=url,
            source_url=source_url,
            local_path=local_path,
            description=description,
        )
        self.image_references.append(img_ref)
        self.touch()
        return img_ref

    def promote_image(self, image_ref: ImageReference, promoted_path: str) -> None:
        """Mark an image as promoted to the final report."""
        image_ref.promoted = True
        image_ref.promoted_path = promoted_path
        self.touch()
