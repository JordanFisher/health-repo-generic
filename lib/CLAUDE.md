# Entity Tracking System - Agent Documentation

This document explains the Health-Repo entity tracking system in detail. **Read this before writing code that modifies tracking.**

## Philosophy

### Why Track Everything?
1. **Context preservation**: Agents work in sessions; tracking persists knowledge across sessions
2. **Audit trail**: Every decision, insight, and change has provenance
3. **Discovery**: Search indexes and metadata enable finding relevant prior work
4. **Review workflow**: Documents flow through creation → review → iteration cycles

### Core Principles
1. **IDs are immutable**: Once generated, never change
2. **Provenance is required**: Every entity records why it was created
3. **Metadata lives alongside**: `.meta.yaml` files parallel documents
4. **Append-only where possible**: Insights and reviews are append-only logs
5. **Use helper functions**: Always use `lib/create.py` functions, never create entities directly

## ID System

### Format: `YYMM-XXXXX`
```
2511-a7Kp3
│││└─────── 5 random base62 chars (~916M combinations)
││└──────── Month (11 = November)
└└───────── Year (25 = 2025)
```

### Implementation (`lib/id.py`)
```python
def generate_id() -> str:
    now = datetime.now(UTC)
    prefix = f"{now.year % 100:02d}{now.month:02d}"
    suffix = _base62_encode(secrets.randbelow(62**5), 5)
    return f"{prefix}-{suffix}"
```

### ID Usage
- **Entities**: Every entity gets an ID on creation (`BaseEntity.id`)
- **Directories**: Prefixed with ID: `proposals/2511-xxxxx-name/`
- **Files**: Reviews use `<id>_review.md` naming

## Entity Classes (`lib/entities/`)

### Base Entity (`base.py`)
All entities inherit from `BaseEntity`:
```python
class BaseEntity(BaseModel):
    id: str = Field(default_factory=generate_id)
    created_at: datetime
    updated_at: datetime
    tags: list[str]
    confidence: int  # 0-9
    provenance: Provenance | None
    provenance_why: str | None
    needs_human_review: bool
    needs_human_review_overview: str | None
```

### Provenance
Records where an entity came from:
```python
class Provenance(BaseModel):
    conversation_id: str
    context_summary: str  # 1-2 sentences
    full_log_path: str
```

### Entity Types

| Entity | File | Purpose |
|--------|------|---------|
| Goal | `goal.py` | What we want to achieve |
| Insight | `insight.py` | Knowledge from research |
| Question | `question.py` | Open questions |
| Decision | `decision.py` | Decisions with rationale |
| Proposal | `proposal.py` | Formal proposals |
| Brainstorm | `brainstorm.py` | Exploratory analysis |
| Review | `review.py` | Document reviews |
| Tag | `tag.py` | Canonical tags |
| GoalProposal | `goal_proposal.py` | Proposed new goals |

## Document Metadata (`lib/entities/document_metadata.py`)

### DocumentMetadata
Stored in `.meta.yaml` files alongside documents:
```python
class DocumentMetadata(BaseModel):
    created_at: datetime
    updated_at: datetime
    doc_type: DocType  # brainstorm, proposal, critique, etc.
    provenance: DocProvenance
    provenance_why: str

    # For search/discovery
    summary: str  # 2-3 sentences
    search_index: list[str]  # Phrases for LLM matching
    tags: list[str]

    # Review tracking
    review_passes: list[ReviewPass]

    # Cross-references
    references: list[str]
    referenced_by: list[str]
```

### Review Tracking
```python
class ReviewPass(BaseModel):
    pass_number: int
    reviewer: ReviewerType  # self, critique, second_opinion, human
    model: str | None
    timestamp: datetime
    result_file: str
    verdict: ReviewVerdict | None  # viable, needs_work, fundamentally_flawed
    summary: str | None
```

## Creation Functions (`lib/create.py`)

**Always use these functions to create entities.** They handle:
- ID generation
- Directory creation (for proposals/brainstorms)
- Meta file creation
- Entity storage
- Logging

### Key Functions

```python
# Proposals create: directory, document, meta file, reviews/ subdir
create_proposal(
    title, description, goal_id, directory_name,
    provenance, provenance_why,
    brainstorm_id=None, tags=None
) -> Proposal

# Brainstorms create: directory, README, meta file, scratch/, reviews/
create_brainstorm(
    title, description, goal_id, directory_name,
    provenance, provenance_why,
    parent_directory=None, parent_proposal_id=None, tags=None
) -> Brainstorm

# Reviews create: <id>_review.md file, meta file, update source's review passes
create_review(
    source_document, review_content, review_type,
    provenance, provenance_why,
    model=None, verdict=None, summary=None,
    source_entity_id=None, tags=None
) -> Review

# Insights are append-only
create_insight(
    content, provenance, provenance_why,
    related_goals=None, related_questions=None,
    tags=None, confidence=5
) -> Insight
```

## Storage (`lib/storage/yaml_store.py`)

### YAML Storage
Most entities use YAML:
```python
load_entities(path, entity_class) -> list[Entity]
save_entities(path, entities)
```

### JSONL Storage (Append-Only)
Insights and reviews use append-only JSONL:
```python
append_jsonl(path, entity)
load_jsonl(path, entity_class) -> list[Entity]
```

## Directory Structure

### Naming Philosophy

**Directories encode semantics; filenames are predictable.**

- The directory name contains the ID and semantic info: `proposals/2511-xxxxx-lipid-lowering/`
- The main file has a **fixed, predictable name**: `proposal.md` or `README.md`
- This enables programmatic access without inspection:
  ```python
  main_doc = Path(proposal_dir) / "proposal.md"  # Always works
  main_doc = Path(brainstorm_dir) / "README.md"  # Always works
  ```
- Avoids redundancy (don't repeat the name in both dir and file)
- Metadata files parallel the main file: `proposal.meta.yaml`, `README.meta.yaml`

**Exception**: Reviews need unique names since multiple exist per directory, so they use `<id>_review_<hint>_<seq>.md`.

### Proposals
```
proposals/
  └── <id>-<name>/
      ├── proposal.md              # Predictable name
      ├── proposal.meta.yaml
      └── reviews/
          ├── <review-id>_review_<hint>_<seq>.md
          └── <review-id>_review_<hint>_<seq>.meta.yaml
```

Example: `proposals/2511-nJGvQ-lipid-lowering/proposal.md`

### Brainstorms
```
brainstorms/
  └── <id>-<name>/
      ├── README.md                # Predictable name
      ├── README.meta.yaml
      ├── scratch/                 # Working files
      └── reviews/
          └── <review-id>_review_<hint>_<seq>.md
```

Example: `brainstorms/2511-zUapT-sleep-analysis/README.md`

### Reviews
Review filenames include a semantic hint and sequence number:
- `2511-xxxxx_review_yield_concerns_1.md`
- `2511-yyyyy_review_second_opinion_2.md`

### Agent State
```
agent-state/
  ├── goals/top-level.yaml
  ├── insights/log.jsonl     # Append-only
  ├── questions/open.yaml
  ├── decisions/log.yaml
  ├── proposals/active.yaml
  ├── brainstorms/active.yaml
  ├── reviews/log.jsonl      # Append-only
  ├── goal-proposals/pending.yaml
  └── tags/canonical.yaml
```

## Session Management (`lib/session.py`)

Sessions track conversation context:
```python
# At start of conversation
init_session(conversation_id)

# Get provenance for entity creation
provenance = get_provenance("Context about what we're doing")

# Track entity creation
log_entity_creation("Insight", insight_id, content_preview)
```

## Common Patterns

### Creating a Proposal with Review
```python
from lib.create import create_proposal, create_review
from lib.entities.review import ReviewType
from lib.session import get_provenance, init_session

init_session("2511-xxxxx")

# Create proposal
proposal = create_proposal(
    title="My Proposal",
    description="Brief description",
    goal_id="2511-goal-id",
    directory_name="my-proposal",
    provenance=get_provenance("Working on feature X"),
    provenance_why="Need formal proposal for team review",
)

# Later, create review
from lib.api_config import get_model_config

critic_config = get_model_config("critic")
review = create_review(
    source_document=proposal.document_path,
    review_content="The review text...",
    review_type=ReviewType.SECOND_OPINION,
    provenance=get_provenance("Reviewing proposal"),
    provenance_why="Getting external perspective",
    model=critic_config.model,
    verdict="needs_work",
)
```

### Recording an Insight
```python
from lib.create import create_insight

insight = create_insight(
    content="Fermented soy is a far richer K2 source than supplements at typical doses.",
    provenance=get_provenance("Researching vitamin K2 sources"),
    provenance_why="Discovered while investigating dietary K2 sources",
    related_goals=["2511-xxxxx"],
    tags=["diet", "supplements", "vitamin-k2"],
    confidence=8,
)
```

## Validation

Before modifying tracking code:
1. Run `uv run python -c "from lib.create import *"` to verify imports
2. Check entity tests if they exist
3. Ensure provenance is always provided
4. Verify meta files are created for documents

## Maintaining Metadata

**Keep `.meta.yaml` summaries in sync with documents.**

When a proposal, brainstorm, or other tracked document changes substantively:
1. Update the `summary` field in the corresponding `.meta.yaml`
2. The summary should reflect the current state, conclusions, and confidence level
3. Use `lib.document_utils.update_meta_yaml()` or edit directly

```python
from lib.document_utils import update_meta_yaml

update_meta_yaml(
    "proposals/2511-xxxxx-name/proposal.md",
    summary="Proposes a lipid-lowering protocol. Post-review: drug X not required. Recommend a 12-week trial.",
)
```

The summary is used for:
- LLM-based file discovery (search_index)
- Quick understanding without reading the full document
- Tracking document evolution

## Anti-Patterns

**Don't:**
- Create entities without using `create_*` functions
- Manually construct IDs
- Skip provenance
- Create documents without meta files
- Modify append-only logs in place
- Let `.meta.yaml` summaries get stale after document changes

**Do:**
- Use helper functions
- Always provide provenance and provenance_why
- Let ID generation happen automatically
- Create meta files for significant documents
- Update `.meta.yaml` summary when documents change substantively
