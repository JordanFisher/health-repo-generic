"""Entity creation utilities with validation and redundancy checking.

All creation functions require provenance - use lib.session to manage this:

    from lib.session import init_session, get_provenance

    init_session()  # At start of conversation

    goal = create_goal(
        title="...",
        description="...",
        provenance_why="User requested this goal during planning session",
        provenance=get_provenance("Created while reviewing cardiovascular options"),
    )
"""

from pathlib import Path

from lib.entities.base import Provenance
from lib.entities.brainstorm import Brainstorm
from lib.entities.decision import Alternative, Decision, Reversibility
from lib.entities.deep_research import DeepResearch, DeepResearchStatus
from lib.entities.goal import Goal
from lib.entities.goal_proposal import GoalProposal
from lib.entities.insight import Insight
from lib.entities.proposal import Proposal
from lib.entities.question import Question
from lib.entities.review import Review, ReviewType
from lib.entities.running_note import RunningNote, RunningNoteStatus
from lib.entities.tag import Tag
from lib.session import log_entity_creation
from lib.storage.yaml_store import append_jsonl, load_entities, load_jsonl, save_entities

# Repository root - adjust as needed
REPO_ROOT = Path(__file__).parent.parent


class EntityExistsError(Exception):
    """Raised when attempting to create a redundant entity."""

    def __init__(self, message: str, existing_id: str):
        super().__init__(message)
        self.existing_id = existing_id


class ValidationError(Exception):
    """Raised when entity validation fails."""

    pass


def _get_agent_state_path() -> Path:
    """Get the agent-state directory path."""
    return REPO_ROOT / "agent-state"


def _check_tag_redundancy(name: str, tags: list[Tag]) -> Tag | None:
    """Check if a similar tag already exists."""
    name_lower = name.lower()
    for tag in tags:
        # Exact match
        if tag.name.lower() == name_lower:
            return tag
        # ID match
        if tag.id.lower() == name_lower:
            return tag
    return None


def create_tag(
    name: str,
    description: str,
    provenance: Provenance,
    provenance_why: str,
    tag_id: str | None = None,
    force_override: bool = False,
) -> Tag:
    """
    Create a new canonical tag.

    Args:
        name: Tag display name
        description: What this tag represents
        provenance: Where this tag came from (required)
        provenance_why: Why this tag is being created now (required)
        tag_id: Optional custom ID (defaults to name.lower() for simplicity)
        force_override: If True, skip redundancy check

    Returns:
        The created Tag

    Raises:
        EntityExistsError: If similar tag exists and force_override is False
    """
    tags_path = _get_agent_state_path() / "tags" / "canonical.yaml"
    existing_tags = load_entities(tags_path, Tag)

    if not force_override:
        existing = _check_tag_redundancy(name, existing_tags)
        if existing:
            raise EntityExistsError(
                f"Similar tag already exists: '{existing.name}' (id={existing.id})",
                existing.id,
            )

    tag = Tag(
        id=tag_id or name.lower().replace(" ", "-").replace("/", "-"),
        name=name,
        description=description,
    )

    existing_tags.append(tag)
    save_entities(tags_path, existing_tags)
    log_entity_creation("Tag", tag.id, name)
    return tag


def _check_goal_redundancy(title: str, goals: list[Goal]) -> Goal | None:
    """Check if a similar goal already exists."""
    title_lower = title.lower()
    for goal in goals:
        if goal.title.lower() == title_lower:
            return goal
        # Check for very similar titles (basic similarity)
        if _titles_similar(title_lower, goal.title.lower()):
            return goal
    return None


def _titles_similar(title1: str, title2: str) -> bool:
    """Basic check if two titles are similar."""
    # Simple word overlap check
    words1 = set(title1.split())
    words2 = set(title2.split())
    if len(words1) == 0 or len(words2) == 0:
        return False
    overlap = len(words1 & words2) / max(len(words1), len(words2))
    return overlap > 0.7


def create_goal(
    title: str,
    description: str,
    provenance: Provenance,
    provenance_why: str,
    parent_id: str | None = None,
    priority: int = 3,
    tags: list[str] | None = None,
    force_override: bool = False,
    local_file: Path | None = None,
) -> Goal:
    """
    Create a new goal.

    Args:
        title: Goal title
        description: Goal description
        provenance: Where this goal came from (required)
        provenance_why: Why this goal is being created now (required)
        parent_id: ID of parent goal (None for top-level)
        priority: 1 (highest) to 5 (lowest)
        tags: List of tag IDs
        force_override: Skip redundancy check
        local_file: If provided, add to this local goals file instead of top-level

    Returns:
        The created Goal

    Raises:
        EntityExistsError: If similar goal exists
        ValidationError: If parent_id doesn't exist
    """
    goals_path = local_file or (_get_agent_state_path() / "goals" / "top-level.yaml")
    existing_goals = load_entities(goals_path, Goal)

    # Also load top-level goals for parent validation if using local file
    all_goals = existing_goals
    if local_file:
        top_level_path = _get_agent_state_path() / "goals" / "top-level.yaml"
        all_goals = existing_goals + load_entities(top_level_path, Goal)

    if not force_override:
        existing = _check_goal_redundancy(title, all_goals)
        if existing:
            raise EntityExistsError(
                f"Similar goal already exists: '{existing.title}' (id={existing.id})",
                existing.id,
            )

    # Validate parent exists
    if parent_id:
        parent_exists = any(g.id == parent_id for g in all_goals)
        if not parent_exists:
            raise ValidationError(f"Parent goal not found: {parent_id}")

    goal = Goal(
        title=title,
        description=description,
        parent_id=parent_id,
        priority=priority,
        tags=tags or [],
        provenance=provenance,
        provenance_why=provenance_why,
    )

    existing_goals.append(goal)
    save_entities(goals_path, existing_goals)
    log_entity_creation("Goal", goal.id, title)
    return goal


def create_insight(
    content: str,
    provenance: Provenance,
    provenance_why: str,
    related_goals: list[str] | None = None,
    related_questions: list[str] | None = None,
    tags: list[str] | None = None,
    confidence: int = 5,
) -> Insight:
    """
    Create and log a new insight.

    Insights are append-only to the log file.

    Args:
        content: The insight content
        provenance: Where this insight came from (required)
        provenance_why: Why this insight is being recorded now (required)
        related_goals: Goal IDs this insight relates to
        related_questions: Question IDs this might answer
        tags: Tag IDs for categorization
        confidence: 0-9 confidence score
    """
    insight = Insight(
        content=content,
        related_goals=related_goals or [],
        related_questions=related_questions or [],
        tags=tags or [],
        confidence=confidence,
        provenance=provenance,
        provenance_why=provenance_why,
    )

    log_path = _get_agent_state_path() / "insights" / "log.jsonl"
    append_jsonl(log_path, insight)
    log_entity_creation(
        "Insight", insight.id, content[:80] + "..." if len(content) > 80 else content
    )
    return insight


def create_question(
    question: str,
    provenance: Provenance,
    provenance_why: str,
    priority: int = 3,
    tags: list[str] | None = None,
) -> Question:
    """
    Create and log a new open question.

    Args:
        question: The question text
        provenance: Where this question came from (required)
        provenance_why: Why this question is being asked now (required)
        priority: 1-5 priority (1 = highest)
        tags: Tag IDs for categorization
    """
    q = Question(
        question=question,
        priority=priority,
        tags=tags or [],
        provenance=provenance,
        provenance_why=provenance_why,
    )

    questions_path = _get_agent_state_path() / "questions" / "open.yaml"
    existing = load_entities(questions_path, Question)
    existing.append(q)
    save_entities(questions_path, existing)
    log_entity_creation("Question", q.id, question[:80] + "..." if len(question) > 80 else question)
    return q


def create_decision(
    decision: str,
    rationale: str,
    provenance: Provenance,
    provenance_why: str,
    alternatives: list[tuple[str, str]] | None = None,
    implications: list[str] | None = None,
    reversibility: Reversibility = Reversibility.COSTLY,
    related_goals: list[str] | None = None,
    tags: list[str] | None = None,
) -> Decision:
    """
    Create and log a new decision.

    Args:
        decision: What was decided
        rationale: Why this decision was made
        provenance: Where this decision came from (required)
        provenance_why: Why this decision is being made now (required)
        alternatives: List of (option, reason_rejected) tuples
        implications: What this decision implies
        reversibility: How hard to reverse this decision
        related_goals: Goal IDs this decision relates to
        tags: Tag IDs for categorization
    """
    alts = [Alternative(option=opt, reason_rejected=reason) for opt, reason in (alternatives or [])]

    d = Decision(
        decision=decision,
        rationale=rationale,
        alternatives_considered=alts,
        implications=implications or [],
        reversibility=reversibility,
        related_goals=related_goals or [],
        tags=tags or [],
        provenance=provenance,
        provenance_why=provenance_why,
    )

    decisions_path = _get_agent_state_path() / "decisions" / "log.yaml"
    existing = load_entities(decisions_path, Decision)
    existing.append(d)
    save_entities(decisions_path, existing)
    log_entity_creation("Decision", d.id, decision[:80] + "..." if len(decision) > 80 else decision)
    return d


def create_brainstorm(
    title: str,
    description: str,
    goal_id: str,
    directory_name: str,
    provenance: Provenance,
    provenance_why: str,
    parent_directory: str | None = None,
    parent_proposal_id: str | None = None,
    proposal_id: str | None = None,
    query: str | None = None,
    context: str | None = None,
    tags: list[str] | None = None,
) -> Brainstorm:
    """
    Create a new brainstorm session.

    This creates the brainstorm entity, directory structure, README, and meta file.

    Directory structure: brainstorms/<id>-<directory_name>/
    Inside: README.md, README.meta.yaml, scratchpad.md, scratch/, reviews/

    The directory name encodes the semantic info; filenames are predictable.
    Given any brainstorm path, the main file is always `README.md`.

    Args:
        title: Brainstorm title
        description: What this brainstorm explores
        goal_id: Goal this brainstorm is investigating
        directory_name: Name for the brainstorm directory (will be prefixed with ID)
        provenance: Where this brainstorm came from (required)
        provenance_why: Why starting this brainstorm now (required)
        parent_directory: Parent directory path (default: brainstorms/)
        parent_proposal_id: If spawned from a proposal, the proposal ID
        proposal_id: Related proposal this brainstorm supports
        query: The problem/question being explored (for subagent workflow)
        context: Background context for the problem (for subagent workflow)
        tags: Tag IDs for categorization
    """
    from lib.document_utils import create_meta_yaml
    from lib.entities.document_metadata import DocProvenance, DocType

    # Create brainstorm entity first to get ID
    brainstorm = Brainstorm(
        title=title,
        description=description,
        goal_id=goal_id,
        directory_path="",  # Will be set below
        scratchpad_path="",  # Will be set below
        parent_proposal_id=parent_proposal_id,
        proposal_id=proposal_id,
        query=query,
        context=context,
        provenance=provenance,
        provenance_why=provenance_why,
    )

    # Determine directory path with ID prefix
    dir_name = f"{brainstorm.id}-{directory_name}"
    if parent_directory:
        dir_path = Path(parent_directory) / dir_name
    else:
        dir_path = Path("brainstorms") / dir_name

    # Update brainstorm with actual paths
    brainstorm.directory_path = str(dir_path)
    brainstorm.scratchpad_path = str(dir_path / "scratchpad.md")

    # Create directory structure
    full_dir_path = REPO_ROOT / dir_path
    full_dir_path.mkdir(parents=True, exist_ok=True)
    (full_dir_path / "scratch").mkdir(exist_ok=True)
    (full_dir_path / "reviews").mkdir(exist_ok=True)

    # Create scratchpad.md for working notes
    scratchpad_content = f"""# Brainstorm Scratchpad: {title}

**Problem/Query**: {query or description}

**Context**: {context or "(No additional context provided)"}

---

## Working Notes

(Agent appends notes here as brainstorming progresses)

## Ideas Generated

(Raw ideas and approaches discovered)

## Local Search Findings

(Relevant insights and prior work found via local search)

## Promising Directions

(Ideas that seem most viable after initial exploration)

"""
    scratchpad_path = full_dir_path / "scratchpad.md"
    scratchpad_path.write_text(scratchpad_content)

    # Build README content with optional query/context
    query_section = f"\n**Problem**: {query}\n" if query else ""
    context_section = f"\n**Context**: {context}\n" if context else ""

    # Create README with purpose header
    readme_content = f"""---
purpose: {description}
related_goals:
  - {goal_id}
related_entities:
  - {brainstorm.id}
status: active
---

# {title}

{description}
{query_section}{context_section}
## Status
Active brainstorming session.

## Ideas Explored
(To be filled as exploration progresses)

## Key Insights
(Link to insights as they emerge)
"""
    readme_path = full_dir_path / "README.md"
    readme_path.write_text(readme_content)

    # Create meta.yaml file for the brainstorm
    create_meta_yaml(
        doc_path=readme_path,
        doc_type=DocType.BRAINSTORM,
        provenance=DocProvenance.BRAINSTORM,
        provenance_why=provenance_why,
        summary=description,
        search_index=[title, directory_name, goal_id] + (tags or []),
        tags=tags or [],
    )

    # Save brainstorm entity
    brainstorms_path = _get_agent_state_path() / "brainstorms" / "active.yaml"
    existing = load_entities(brainstorms_path, Brainstorm)
    existing.append(brainstorm)
    save_entities(brainstorms_path, existing)
    log_entity_creation("Brainstorm", brainstorm.id, title)

    return brainstorm


def update_brainstorm(
    brainstorm_id: str,
    summary: str | None = None,
    key_ideas: list[str] | None = None,
    status: str | None = None,
    tags: list[str] | None = None,
    ideas_explored: list[str] | None = None,
    key_insights: list[str] | None = None,
) -> Brainstorm | None:
    """
    Update an existing brainstorm entity.

    Args:
        brainstorm_id: ID of the brainstorm to update
        summary: New summary of findings
        key_ideas: List of key ideas generated
        status: New status (active, paused, completed, archived)
        tags: New tags (also updates meta.yaml)
        ideas_explored: List of ideas that were explored
        key_insights: List of insight IDs discovered

    Returns:
        Updated Brainstorm or None if not found
    """
    from lib.document_utils import load_meta_yaml, save_meta_yaml
    from lib.entities.brainstorm import BrainstormStatus

    brainstorms_path = _get_agent_state_path() / "brainstorms" / "active.yaml"
    if not brainstorms_path.exists():
        return None

    all_brainstorms = load_entities(brainstorms_path, Brainstorm)
    brainstorm = next((b for b in all_brainstorms if b.id == brainstorm_id), None)

    if brainstorm is None:
        return None

    # Update fields
    if summary is not None:
        brainstorm.summary = summary
    if key_ideas is not None:
        brainstorm.key_ideas = key_ideas
    if status is not None:
        status_map = {
            "active": BrainstormStatus.ACTIVE,
            "paused": BrainstormStatus.PAUSED,
            "completed": BrainstormStatus.COMPLETED,
            "archived": BrainstormStatus.ARCHIVED,
        }
        if status.lower() in status_map:
            brainstorm.status = status_map[status.lower()]
    if tags is not None:
        brainstorm.tags = tags
    if ideas_explored is not None:
        brainstorm.ideas_explored = ideas_explored
    if key_insights is not None:
        brainstorm.key_insights = key_insights

    brainstorm.touch()

    # Save updated list
    updated_list = [b if b.id != brainstorm_id else brainstorm for b in all_brainstorms]
    save_entities(brainstorms_path, updated_list)

    # Update meta.yaml if README exists
    readme_path = REPO_ROOT / brainstorm.directory_path / "README.md"
    if readme_path.exists():
        meta = load_meta_yaml(readme_path)
        if meta:
            if summary:
                meta.summary = f"Brainstorm: {brainstorm.title}. {summary[:200]}"
            if tags:
                meta.tags = tags
            save_meta_yaml(readme_path, meta)

    return brainstorm


def create_proposal(
    title: str,
    description: str,
    goal_id: str,
    directory_name: str,
    provenance: Provenance,
    provenance_why: str,
    axioms: str,
    constraints: str,
    parent_proposal_id: str | None,  # Required explicit - None for top-level
    brainstorm_id: str | None = None,
    tags: list[str] | None = None,
) -> Proposal:
    """
    Create a new proposal document.

    This creates the proposal entity, directory structure, main document, and meta file.

    Directory structure: proposals/<id>-<directory_name>/
    Inside: proposal.md, proposal.meta.yaml, reviews/

    The directory name encodes the semantic info; filenames are predictable.
    Given any proposal path, the main file is always `proposal.md`.

    Args:
        title: Proposal title
        description: Brief summary of the proposal
        goal_id: Goal this proposal addresses
        directory_name: Name for the proposal directory (will be prefixed with ID)
        provenance: Where this proposal came from (required)
        provenance_why: Why writing this proposal now (required)
        axioms: Assumptions taken as given (REQUIRED - pass "" if none).
            Reviewers will assume these are true and not critique them.
        constraints: Hard requirements the proposal must satisfy (REQUIRED - pass "" if none).
            These define success criteria for the proposal.
        parent_proposal_id: ID of parent proposal (REQUIRED explicit - use None for top-level).
            Sub-proposals must specify their parent so hierarchy is tracked.
        brainstorm_id: If from a brainstorm, creates in that directory
        tags: Tag IDs for categorization
    """
    from lib.document_utils import create_meta_yaml
    from lib.entities.document_metadata import DocProvenance, DocType

    # Create proposal entity first to get ID
    proposal = Proposal(
        title=title,
        description=description,
        goal_id=goal_id,
        document_path="",  # Will be set below
        source_brainstorms=[brainstorm_id] if brainstorm_id else [],
        parent_proposal_id=parent_proposal_id,
        tags=tags or [],
        provenance=provenance,
        provenance_why=provenance_why,
    )

    # Determine directory path with ID prefix
    dir_name = f"{proposal.id}-{directory_name}"
    if brainstorm_id:
        # Load brainstorm to get directory
        brainstorms_path = _get_agent_state_path() / "brainstorms" / "active.yaml"
        brainstorms = load_entities(brainstorms_path, Brainstorm)
        brainstorm = next((b for b in brainstorms if b.id == brainstorm_id), None)
        if brainstorm:
            dir_path = Path(brainstorm.directory_path) / "proposals" / dir_name
        else:
            dir_path = Path("proposals") / dir_name
    else:
        dir_path = Path("proposals") / dir_name

    # Create directory structure
    full_dir_path = REPO_ROOT / dir_path
    full_dir_path.mkdir(parents=True, exist_ok=True)
    (full_dir_path / "reviews").mkdir(exist_ok=True)

    # Copy checklist template
    checklist_template = REPO_ROOT / "templates" / "proposal-checklist.md"
    checklist_dest = full_dir_path / "CHECKLIST.md"
    if checklist_template.exists():
        import shutil

        shutil.copy(checklist_template, checklist_dest)

    # Create scratchpad.md for working notes
    scratchpad_content = f"""# {title} - Working Notes

<!-- Use this file for working notes, brainstorm outputs, research findings, and review summaries.
     Keep CHECKLIST.md focused on just the checklist items. -->

## Notes

"""
    scratchpad_path = full_dir_path / "scratchpad.md"
    scratchpad_path.write_text(scratchpad_content)

    # Create main proposal document (predictable name: proposal.md)
    doc_path = dir_path / "proposal.md"
    proposal.document_path = str(doc_path)

    # Format axioms and constraints sections
    axioms_content = axioms if axioms else "(None specified)"
    constraints_content = constraints if constraints else "(None specified)"

    full_doc_path = REPO_ROOT / doc_path
    doc_content = f"""---
purpose: {description}
related_goals:
  - {goal_id}
related_entities:
  - {proposal.id}
status: draft
created_at: {proposal.created_at.strftime('%Y-%m-%d')}
---

# {title}

## Summary
{description}

## Axioms

> **What are axioms?** Assumptions that reviewers should take as TRUE for this proposal.
> Do not critique axioms - focus on whether the proposal achieves its constraints given these axioms.

{axioms_content}

## Constraints

> **What are constraints?** Hard requirements the proposal MUST satisfy. These define success/failure.
> A proposal that doesn't meet its constraints should be marked NEEDS WORK or FUNDAMENTALLY FLAWED.

{constraints_content}

---

## Background
(Context and motivation)

## Proposal
(Detailed proposal content)

## Rationale
(Why this approach)

## Alternatives Considered
(What else was considered)

## Risks and Mitigations
(Potential issues and how to address them)

## Open Questions
(Unresolved questions)
"""
    full_doc_path.write_text(doc_content)

    # Create meta.yaml file for the proposal
    create_meta_yaml(
        doc_path=full_doc_path,
        doc_type=DocType.PROPOSAL,
        provenance=DocProvenance.BRAINSTORM if brainstorm_id else DocProvenance.PROPOSAL,
        provenance_why=provenance_why,
        summary=description,
        search_index=[title, directory_name, goal_id] + (tags or []),
        tags=tags or [],
    )

    # Save proposal entity
    proposals_path = _get_agent_state_path() / "proposals" / "active.yaml"
    existing = load_entities(proposals_path, Proposal)

    # Update parent's child_proposal_ids if this is a sub-proposal
    if parent_proposal_id:
        for p in existing:
            if p.id == parent_proposal_id:
                if proposal.id not in p.child_proposal_ids:
                    p.child_proposal_ids.append(proposal.id)
                break

    existing.append(proposal)
    save_entities(proposals_path, existing)
    log_entity_creation("Proposal", proposal.id, title)

    return proposal


def create_goal_proposal(
    title: str,
    description: str,
    rationale: str,
    source_context: str,
    provenance: Provenance,
    provenance_why: str,
    proposed_parent_id: str | None = None,
    proposed_priority: int = 3,
    related_goals: list[str] | None = None,
    tags: list[str] | None = None,
) -> GoalProposal:
    """
    Create a proposal for a new goal.

    Args:
        title: Proposed goal title
        description: Proposed goal description
        rationale: Why this goal should exist
        source_context: Where this idea came from
        provenance: Conversation provenance (required)
        provenance_why: Why proposing this goal now (required)
        proposed_parent_id: Suggested parent goal
        proposed_priority: Suggested priority (1-5)
        related_goals: Related goal IDs
        tags: Tag IDs for categorization
    """
    gp = GoalProposal(
        title=title,
        description=description,
        rationale=rationale,
        source_context=source_context,
        proposed_parent_id=proposed_parent_id,
        proposed_priority=proposed_priority,
        related_goals=related_goals or [],
        tags=tags or [],
        provenance=provenance,
        provenance_why=provenance_why,
    )

    proposals_path = _get_agent_state_path() / "goal-proposals" / "pending.yaml"
    existing = load_entities(proposals_path, GoalProposal)
    existing.append(gp)
    save_entities(proposals_path, existing)
    log_entity_creation("GoalProposal", gp.id, title)
    return gp


def get_next_pass_number(reviews_dir: Path) -> int:
    """
    Get the next sequential pass number from existing reviews.

    Args:
        reviews_dir: Path to the reviews/ directory

    Returns:
        Next pass number (1 if no reviews exist)
    """
    if not reviews_dir.exists():
        return 1

    max_pass = 0
    # Load all Review entities and find max pass number for this directory
    reviews_path = _get_agent_state_path() / "reviews" / "log.jsonl"
    if reviews_path.exists():
        reviews = load_jsonl(reviews_path, Review)
        for review in reviews:
            # Check if this review is in the same reviews directory
            review_parent = Path(review.document_path).parent
            if str(review_parent) == str(reviews_dir) or review_parent.name == reviews_dir.name:
                max_pass = max(max_pass, review.pass_number)

    return max_pass + 1


def create_review(
    source_document: str | Path,
    review_content: str,
    review_type: ReviewType,
    provenance: Provenance,
    provenance_why: str,
    hint: str | None = None,
    model: str | None = None,
    verdict: str | None = None,
    summary: str | None = None,
    source_entity_id: str | None = None,
    tags: list[str] | None = None,
    input_prompt: str | None = None,
) -> Review:
    """
    Create a review file with proper ID-based naming.

    This creates:
    - The Review entity (generates ID)
    - The review file as <id>_review_<hint>_<seq>.md in the source's reviews/ directory
    - Optionally, an input file as <id>_review_input.md (full prompt sent to reviewer)
    - A meta.yaml for the review file
    - Updates the source document's metadata with review pass info

    Filename format: <id>_review_<hint>_<seq>.md
    Example: 2511-xxxxx_review_yield_concerns_3.md

    Args:
        source_document: Path to the document being reviewed
        review_content: The review text content
        review_type: Type of review (SECOND_OPINION, SELF_CRITIQUE, etc.)
        provenance: Where this review came from (required)
        provenance_why: Why this review is being created (required)
        hint: Semantic hint for the filename (e.g., "yield_concerns", "initial_review")
        model: Model used for the review (use api_config to get model name)
        verdict: Review verdict (viable, needs_work, fundamentally_flawed, etc.)
        summary: Brief summary of the review
        source_entity_id: ID of the entity being reviewed (proposal, brainstorm, etc.)
        tags: Tag IDs for categorization
        input_prompt: Full prompt sent to the reviewer (saved as <id>_review_input.md)

    Returns:
        The created Review entity
    """
    from lib.document_utils import create_meta_yaml, load_meta_yaml, save_meta_yaml
    from lib.entities.document_metadata import (
        DocProvenance,
        DocType,
        ReviewerType,
        ReviewVerdict,
    )

    source_path = Path(source_document)
    if not (REPO_ROOT / source_path).exists():
        raise FileNotFoundError(f"Source document not found: {source_path}")

    # Set up reviews directory
    reviews_dir = source_path.parent / "reviews"
    full_reviews_dir = REPO_ROOT / reviews_dir
    full_reviews_dir.mkdir(parents=True, exist_ok=True)

    # Determine pass number
    pass_number = get_next_pass_number(full_reviews_dir)

    # Parse verdict if provided
    verdict_enum = None
    if verdict:
        verdict_map = {
            "viable": ReviewVerdict.VIABLE,
            "needs_work": ReviewVerdict.NEEDS_WORK,
            "needs work": ReviewVerdict.NEEDS_WORK,
            "fundamentally_flawed": ReviewVerdict.FUNDAMENTALLY_FLAWED,
            "fundamentally flawed": ReviewVerdict.FUNDAMENTALLY_FLAWED,
            "promising": ReviewVerdict.PROMISING,
            "unclear": ReviewVerdict.UNCLEAR,
        }
        verdict_enum = verdict_map.get(verdict.lower())

    # Create review entity first to get ID
    review = Review(
        source_document=str(source_path),
        source_entity_id=source_entity_id,
        review_type=review_type,
        model=model,
        pass_number=pass_number,
        verdict=verdict_enum,
        summary=summary,
        document_path="",  # Will be set below
        tags=tags or [],
        provenance=provenance,
        provenance_why=provenance_why,
    )

    # Count existing review files to get sequence number
    existing_reviews = list(full_reviews_dir.glob("*.md"))
    seq_number = len(existing_reviews) + 1

    # Normalize hint: replace spaces with underscores, lowercase
    hint_part = ""
    if hint:
        hint_normalized = hint.lower().replace(" ", "_").replace("-", "_")
        hint_part = f"_{hint_normalized}"

    # Create review file with ID-based naming: <id>_review_<hint>_<seq>.md
    review_filename = f"{review.id}_review{hint_part}_{seq_number}.md"
    review_path = reviews_dir / review_filename
    review.document_path = str(review_path)

    full_review_path = REPO_ROOT / review_path

    # Build review file content
    header = f"""---
purpose: {review_type.value.replace('_', ' ').title()} (Pass {pass_number})
source_file: {source_path.name}
review_id: {review.id}
model: {model or "unknown"}
timestamp: {review.created_at.isoformat()}
verdict: {verdict_enum.value if verdict_enum else "unclear"}
---

# Review: {source_path.stem}
## Pass {pass_number}

**Model**: {model or "N/A"}
**Verdict**: {verdict_enum.value.upper().replace('_', ' ') if verdict_enum else "UNCLEAR"}

---

"""
    full_review_path.write_text(header + review_content)

    # Save the input prompt if provided
    if input_prompt:
        input_filename = f"{review.id}_review_input.md"
        input_path = reviews_dir / input_filename
        full_input_path = REPO_ROOT / input_path

        input_header = f"""---
purpose: Input prompt sent to reviewer
review_id: {review.id}
review_file: {review_filename}
model: {model or "unknown"}
timestamp: {review.created_at.isoformat()}
---

# Review Input: {source_path.stem}

This is the full prompt that was sent to the reviewer model.

---

"""
        full_input_path.write_text(input_header + input_prompt)

    # Create meta.yaml for the review file
    reviewer_type_map = {
        ReviewType.SECOND_OPINION: DocProvenance.SECOND_OPINION,
        ReviewType.SELF_CRITIQUE: DocProvenance.CRITIQUE,
        ReviewType.PEER_REVIEW: DocProvenance.CRITIQUE,
        ReviewType.HUMAN_REVIEW: DocProvenance.MANUAL,
    }

    create_meta_yaml(
        doc_path=full_review_path,
        doc_type=DocType.CRITIQUE,
        provenance=reviewer_type_map.get(review_type, DocProvenance.CRITIQUE),
        provenance_why=provenance_why,
        summary=summary
        or f"{review_type.value.replace('_', ' ').title()} of {source_path.stem}. Verdict: {verdict_enum.value if verdict_enum else 'unclear'}.",
        search_index=[
            f"review of {source_path.stem}",
            f"critique pass {pass_number}",
            f"{review_type.value} {source_path.name}",
        ],
        tags=tags or [],
        source_document=str(source_path),
    )

    # Update source document's metadata with review pass info
    source_full_path = REPO_ROOT / source_path
    source_meta = load_meta_yaml(source_full_path)
    if source_meta:
        reviewer_map = {
            ReviewType.SECOND_OPINION: ReviewerType.SECOND_OPINION,
            ReviewType.SELF_CRITIQUE: ReviewerType.SELF,
            ReviewType.PEER_REVIEW: ReviewerType.CRITIQUE,
            ReviewType.HUMAN_REVIEW: ReviewerType.HUMAN,
        }
        source_meta.add_review_pass(
            reviewer=reviewer_map.get(review_type, ReviewerType.CRITIQUE),
            model=model,
            result_file=str(review_path.relative_to(source_path.parent)),
            verdict=verdict_enum,
            summary=summary
            or (review_content[:200] + "..." if len(review_content) > 200 else review_content),
        )
        save_meta_yaml(source_full_path, source_meta)

    # Save review entity
    reviews_log_path = _get_agent_state_path() / "reviews" / "log.jsonl"
    append_jsonl(reviews_log_path, review)
    log_entity_creation("Review", review.id, f"Review of {source_path.name}")

    return review


def create_deep_research(
    title: str,
    semantic_name: str,
    query: str,
    context: str,
    provenance: Provenance,
    provenance_why: str,
    goal_id: str | None = None,
    proposal_id: str | None = None,
    brainstorm_id: str | None = None,
    tags: list[str] | None = None,
) -> DeepResearch:
    """
    Create a new deep research session with directory structure.

    This creates:
    - deep-research/<id>-<semantic_name>/
        - report.md (placeholder, populated when complete)
        - scratchpad.md (for ongoing notes)
        - references/ (for downloaded sources)
        - meta.yaml (provenance and metadata)

    Args:
        title: Descriptive title for the research
        semantic_name: Short name with underscores (e.g., "magnesium_forms_sleep")
        query: The research question or problem to investigate
        context: Background context for the research
        provenance: Where this research came from (required)
        provenance_why: Why starting this research now (required)
        goal_id: Optional goal this research supports
        proposal_id: Optional proposal this research informs
        brainstorm_id: Optional brainstorm this research supports
        tags: Tag IDs for categorization

    Returns:
        DeepResearch entity with paths to all created files/directories
    """
    from lib.document_utils import create_meta_yaml
    from lib.entities.document_metadata import DocProvenance, DocType

    # Create deep research entity first to get ID
    research = DeepResearch(
        title=title,
        semantic_name=semantic_name,
        query=query,
        context=context,
        directory_path="",  # Will be set below
        scratchpad_path="",  # Will be set below
        goal_id=goal_id,
        proposal_id=proposal_id,
        brainstorm_id=brainstorm_id,
        tags=tags or [],
        provenance=provenance,
        provenance_why=provenance_why,
    )

    # Create directory structure
    dir_name = f"{research.id}-{semantic_name}"
    dir_path = Path("deep-research") / dir_name
    full_dir_path = REPO_ROOT / dir_path

    full_dir_path.mkdir(parents=True, exist_ok=True)
    (full_dir_path / "references").mkdir(exist_ok=True)

    # Update research with actual paths
    research.directory_path = str(dir_path)
    research.scratchpad_path = str(dir_path / "scratchpad.md")
    research.report_path = str(dir_path / "report.md")

    # Create scratchpad.md
    scratchpad_content = f"""# Research Scratchpad: {title}

**Query**: {query}

**Context**: {context}

---

## Notes

(Agent appends findings here as research progresses)

## References Found

(Links and summaries of sources discovered)

## Image References

(URLs and descriptions of potentially useful images)

"""
    scratchpad_path = full_dir_path / "scratchpad.md"
    scratchpad_path.write_text(scratchpad_content)

    # Create placeholder report.md
    report_content = f"""---
purpose: Deep research report on {semantic_name.replace('_', ' ')}
related_goals:
  - {goal_id or 'none'}
related_entities:
  - {research.id}
status: in_progress
---

# {title}

> **Status**: Research in progress...

## TLDR

(Summary will be added when research is complete)

## Key Findings

(Findings will be added when research is complete)

---

## Research Question

{query}

## Context

{context}

## Detailed Findings

(To be populated)

## References

(To be populated)

"""
    report_path = full_dir_path / "report.md"
    report_path.write_text(report_content)

    # Build search index
    search_index = [title, semantic_name.replace("_", " "), query[:100]]
    if goal_id:
        search_index.append(goal_id)
    if proposal_id:
        search_index.append(proposal_id)
    if brainstorm_id:
        search_index.append(brainstorm_id)
    search_index.extend(tags or [])

    # Create meta.yaml for the report
    create_meta_yaml(
        doc_path=report_path,
        doc_type=DocType.RESEARCH,
        provenance=DocProvenance.RESEARCH,
        provenance_why=provenance_why,
        summary=f"Deep research: {title}. Query: {query[:200]}",
        search_index=search_index,
        tags=tags or [],
    )

    # Save entity to JSONL log (append-only like insights)
    research_log_path = _get_agent_state_path() / "deep-research" / "log.jsonl"
    research_log_path.parent.mkdir(parents=True, exist_ok=True)
    append_jsonl(research_log_path, research)
    log_entity_creation("DeepResearch", research.id, title)

    return research


def update_deep_research(
    research_id: str,
    summary: str | None = None,
    key_findings: list[str] | None = None,
    status: DeepResearchStatus | None = None,
    tags: list[str] | None = None,
    search_index: list[str] | None = None,
) -> DeepResearch | None:
    """
    Update an existing deep research entity.

    Args:
        research_id: ID of the deep research to update
        summary: New summary/TLDR
        key_findings: List of key findings
        status: New status
        tags: New tags (also updates meta.yaml)
        search_index: New search index for meta.yaml

    Returns:
        Updated DeepResearch or None if not found
    """
    from lib.document_utils import load_meta_yaml, save_meta_yaml

    # Load from log
    research_log_path = _get_agent_state_path() / "deep-research" / "log.jsonl"
    if not research_log_path.exists():
        return None

    all_research = load_jsonl(research_log_path, DeepResearch)
    research = next((r for r in all_research if r.id == research_id), None)

    if research is None:
        return None

    # Update fields
    if summary is not None:
        research.summary = summary
    if key_findings is not None:
        research.key_findings = key_findings
    if status is not None:
        research.status = status
    if tags is not None:
        research.tags = tags

    research.touch()

    # Re-write log (not ideal but simple for now)
    updated_list = [r if r.id != research_id else research for r in all_research]
    research_log_path.write_text("")  # Clear
    for r in updated_list:
        append_jsonl(research_log_path, r)

    # Update meta.yaml if report exists
    if research.report_path:
        report_full_path = REPO_ROOT / research.report_path
        if report_full_path.exists():
            meta = load_meta_yaml(report_full_path)
            if meta:
                if summary:
                    meta.summary = f"Deep research: {research.title}. {summary[:200]}"
                if tags:
                    meta.tags = tags
                if search_index:
                    meta.search_index = search_index
                save_meta_yaml(report_full_path, meta)

    return research


def track_image(
    path: str,
    description: str,
    source_url: str | None = None,
    tags: list[str] | None = None,
    research_id: str | None = None,
    provenance: Provenance | None = None,
    provenance_why: str | None = None,
) -> dict:
    """
    Track an image in the images log for searchability.

    When deep research (or any process) saves a useful image, call this to
    add it to the searchable image index.

    Args:
        path: Path to the saved image file (relative to repo root)
        description: Description of what the image shows
        source_url: Original URL where image was found (optional)
        tags: Tags for categorization and search
        research_id: ID of deep research session that found this (optional)
        provenance: Provenance for tracking
        provenance_why: Why this image was saved

    Returns:
        Dict with the tracked image data including generated ID
    """
    from lib.id import generate_id

    image_id = generate_id()

    image_data = {
        "id": image_id,
        "path": path,
        "description": description,
        "source_url": source_url or "",
        "tags": tags or [],
        "research_id": research_id,
        "provenance": provenance.model_dump() if provenance else None,
        "provenance_why": provenance_why,
    }

    # Ensure directory exists
    images_log_path = _get_agent_state_path() / "images" / "log.jsonl"
    images_log_path.parent.mkdir(parents=True, exist_ok=True)

    # Append to JSONL log
    import json

    with open(images_log_path, "a") as f:
        f.write(json.dumps(image_data) + "\n")

    log_entity_creation(
        "Image", image_id, description[:50] + "..." if len(description) > 50 else description
    )

    return image_data


def get_tracked_images(
    tags: list[str] | None = None,
    research_id: str | None = None,
) -> list[dict]:
    """
    Get tracked images, optionally filtered by tags or research ID.

    Args:
        tags: Filter by these tags (OR logic)
        research_id: Filter to images from this research session

    Returns:
        List of image data dicts
    """
    import json

    images_log_path = _get_agent_state_path() / "images" / "log.jsonl"
    if not images_log_path.exists():
        return []

    images = []
    with open(images_log_path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    img = json.loads(line)
                    # Filter by research_id if specified
                    if research_id and img.get("research_id") != research_id:
                        continue
                    # Filter by tags if specified
                    if tags:
                        img_tags = [t.lower() for t in img.get("tags", [])]
                        if not any(t.lower() in img_tags for t in tags):
                            continue
                    images.append(img)
                except json.JSONDecodeError:
                    continue

    return images


# =============================================================================
# RUNNING NOTES
# =============================================================================


def create_running_note(
    title: str,
    semantic_name: str,
    description: str,
    provenance: Provenance,
    provenance_why: str,
    related_goals: list[str] | None = None,
    tags: list[str] | None = None,
) -> RunningNote:
    """
    Create a new running note for ongoing themed conversations.

    Running notes track themed, ongoing discussions that evolve over time.
    Each running note has:
    - history.md: Timestamped entries tracking the evolution
    - current_state.md: Current conclusions and recommendations

    Args:
        title: Display title (e.g., "Heart Health")
        semantic_name: Directory name with underscores (e.g., "heart_health")
        description: What this running note tracks
        provenance: Where this running note came from (required)
        provenance_why: Why creating this note now (required)
        related_goals: Goal IDs this note relates to
        tags: Tag IDs for categorization

    Returns:
        RunningNote entity with paths to created files
    """
    from lib.document_utils import create_meta_yaml
    from lib.entities.document_metadata import DocProvenance, DocType

    # Create running note entity first to get ID
    note = RunningNote(
        title=title,
        semantic_name=semantic_name,
        description=description,
        directory_path="",  # Will be set below
        history_path="",  # Will be set below
        current_state_path="",  # Will be set below
        related_goals=related_goals or [],
        tags=tags or [],
        provenance=provenance,
        provenance_why=provenance_why,
    )

    # Create directory structure
    dir_name = f"{note.id}-{semantic_name}"
    dir_path = Path("running-notes") / dir_name
    full_dir_path = REPO_ROOT / dir_path

    full_dir_path.mkdir(parents=True, exist_ok=True)

    # Update note with actual paths
    note.directory_path = str(dir_path)
    note.history_path = str(dir_path / "history.md")
    note.current_state_path = str(dir_path / "current_state.md")

    # Create history.md
    history_content = f"""# {title} - History

Timestamped entries tracking the evolution of this topic.

---

"""
    history_path = full_dir_path / "history.md"
    history_path.write_text(history_content)

    # Create current_state.md
    current_state_content = f"""# {title} - Current State

## Overview
{description}

## Current Understanding
*To be filled in as the conversation progresses.*

## Active Questions
-

## Current Recommendations
-

## Key Decisions
-
"""
    current_state_path = full_dir_path / "current_state.md"
    current_state_path.write_text(current_state_content)

    # Create user_observations.md for personal tracking
    observations_content = f"""# {title} - User Observations & Timeline

**Purpose:** Track personal observations, symptoms, test results, and changes over time. Each entry should be timestamped.

---

## Format Guide
```
### [YYYY-MM-DD] Entry Title
- **Observation:** What you noticed
- **Context:** What might have caused it
- **Severity:** 1-10 scale if applicable
- **Action taken:** What you did about it
- **Outcome:** What happened
```

---

## Historical Timeline

*(Add historical events with approximate dates)*

---

## Ongoing Observations

*(Add new observations below with timestamps)*

---

## Test Results Log

| Date | Test | Result | Reference | Notes |
|------|------|--------|-----------|-------|
| | | | | |

---

## Changes Made

| Date | Change | Reason | Effect |
|------|--------|--------|--------|
| | | | |
"""
    observations_path = full_dir_path / "user_observations.md"
    observations_path.write_text(observations_content)

    # Create meta.yaml for history.md
    create_meta_yaml(
        doc_path=history_path,
        doc_type=DocType.DISCUSSION,
        provenance=DocProvenance.DISCUSSION,
        provenance_why=provenance_why,
        summary=f"Running note: {title}. {description[:200]}",
        search_index=[title, semantic_name.replace("_", " ")] + (tags or []),
        tags=tags or [],
    )

    # Save entity to JSONL log
    notes_log_path = _get_agent_state_path() / "running-notes" / "log.jsonl"
    notes_log_path.parent.mkdir(parents=True, exist_ok=True)
    append_jsonl(notes_log_path, note)
    log_entity_creation("RunningNote", note.id, title)

    return note


def add_running_note_entry(
    note_id: str,
    content: str,
    entry_type: str = "discussion",
) -> RunningNote | None:
    """
    Add a timestamped entry to a running note's history.

    Args:
        note_id: ID of the running note
        content: The entry content
        entry_type: Type of entry (discussion, insight, decision, research, update)

    Returns:
        Updated RunningNote or None if not found
    """
    from datetime import UTC, datetime

    # Load note
    notes_log_path = _get_agent_state_path() / "running-notes" / "log.jsonl"
    if not notes_log_path.exists():
        return None

    all_notes = load_jsonl(notes_log_path, RunningNote)
    note = next((n for n in all_notes if n.id == note_id), None)

    if note is None:
        return None

    # Format entry
    timestamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    entry = f"""
## [{timestamp}] {entry_type.title()}

{content}

---
"""

    # Append to history
    history_path = REPO_ROOT / note.history_path
    with open(history_path, "a") as f:
        f.write(entry)

    # Update note metadata
    note.entry_count += 1
    note.last_entry_at = datetime.now(UTC)
    note.touch()

    # Re-write log
    updated_list = [n if n.id != note_id else note for n in all_notes]
    notes_log_path.write_text("")  # Clear
    for n in updated_list:
        append_jsonl(notes_log_path, n)

    return note


def get_running_note(note_id: str) -> RunningNote | None:
    """Get a running note by ID."""
    notes_log_path = _get_agent_state_path() / "running-notes" / "log.jsonl"
    if not notes_log_path.exists():
        return None

    all_notes = load_jsonl(notes_log_path, RunningNote)
    return next((n for n in all_notes if n.id == note_id), None)


def get_active_running_notes() -> list[RunningNote]:
    """Get all active running notes."""
    notes_log_path = _get_agent_state_path() / "running-notes" / "log.jsonl"
    if not notes_log_path.exists():
        return []

    all_notes = load_jsonl(notes_log_path, RunningNote)
    return [n for n in all_notes if n.status == RunningNoteStatus.ACTIVE]


def update_running_note(
    note_id: str,
    summary: str | None = None,
    status: RunningNoteStatus | None = None,
    tags: list[str] | None = None,
    related_goals: list[str] | None = None,
) -> RunningNote | None:
    """
    Update a running note's metadata.

    Args:
        note_id: ID of the running note
        summary: New summary for CLAUDE.md
        status: New status
        tags: New tags
        related_goals: Updated related goals

    Returns:
        Updated RunningNote or None if not found
    """
    notes_log_path = _get_agent_state_path() / "running-notes" / "log.jsonl"
    if not notes_log_path.exists():
        return None

    all_notes = load_jsonl(notes_log_path, RunningNote)
    note = next((n for n in all_notes if n.id == note_id), None)

    if note is None:
        return None

    if summary is not None:
        note.summary = summary
    if status is not None:
        note.status = status
    if tags is not None:
        note.tags = tags
    if related_goals is not None:
        note.related_goals = related_goals

    note.touch()

    # Re-write log
    updated_list = [n if n.id != note_id else note for n in all_notes]
    notes_log_path.write_text("")  # Clear
    for n in updated_list:
        append_jsonl(notes_log_path, n)

    return note


# =============================================================================
