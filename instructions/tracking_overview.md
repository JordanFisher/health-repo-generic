# Health-Repo Tracking System Overview

This document provides a brief overview of the entity tracking system used in this repository.

## Core Concepts

### Entity IDs
All entities have unique IDs in format `YYMM-XXXXX` (e.g., `2511-a7Kp3`):
- `YYMM`: Year and month of creation (e.g., `2511` = November 2025)
- `XXXXX`: 5-character base62 random suffix (~916M combinations/month)

IDs are **immutable** - once created, they never change.

### Directory Structure with IDs
Brainstorms and proposals use ID-prefixed directories with **predictable filenames**:
```
proposals/<id>-<name>/
  ├── proposal.md             # Always this name
  ├── proposal.meta.yaml
  └── reviews/
      └── <review-id>_review_<hint>_<seq>.md

brainstorms/<id>-<name>/
  ├── README.md               # Always this name
  ├── README.meta.yaml
  ├── scratch/
  └── reviews/
```

**Philosophy**: Directories encode semantics; filenames are predictable. This enables:
```python
main_doc = Path(proposal_dir) / "proposal.md"  # Always works
```

Review filenames include a semantic hint and sequence number:
- `2511-xxxxx_review_yield_concerns_1.md`
- `2511-yyyyy_review_second_opinion_2.md`

### Metadata Files (.meta.yaml)
Every significant document has a parallel `.meta.yaml` file containing:
- **Provenance**: Why and how the document was created
- **Summary**: 2-3 sentence description for search
- **Search index**: Phrases for LLM-based file finding
- **Tags**: Categorization
- **Review passes**: History of reviews with verdicts

**Checking review status** (use these helpers instead of parsing manually):
```python
from lib.document_utils import get_latest_verdict, needs_more_reviews, get_review_history

verdict = get_latest_verdict("proposals/2511-xyz/proposal.md")  # "viable", "needs_work", etc.
needs_review = needs_more_reviews("proposals/2511-xyz/proposal.md")  # True/False
history = get_review_history("proposals/2511-xyz/proposal.md")  # List of review dicts
```

### Agent State (`agent-state/`)
Persistent storage for entities:
- `goals/top-level.yaml` - Active goals
- `insights/log.jsonl` - Append-only insight log
- `questions/open.yaml` - Open questions
- `decisions/log.yaml` - Recorded decisions
- `proposals/active.yaml` - Active proposal entities
- `brainstorms/active.yaml` - Active brainstorm entities
- `reviews/log.jsonl` - All review entities

## Key Entities

| Entity | Purpose | Storage |
|--------|---------|---------|
| Goal | What we want to achieve | YAML |
| Insight | Knowledge gained from research | JSONL (append-only) |
| Question | Open questions to investigate | YAML |
| Decision | Decisions with rationale | YAML |
| Proposal | Formal proposals | YAML + directory |
| Brainstorm | Exploratory analysis | YAML + directory |
| Review | Document reviews/critiques | JSONL + file |

## For Agents Writing Code

**Before modifying the tracking system**, read:
- `lib/CLAUDE.md` - Detailed tracking system documentation
- `lib/entities/` - Entity class definitions
- `lib/create.py` - Entity creation functions
- `lib/document_utils.py` - Metadata utilities

## Quick Reference

Create entities via `lib/create.py`:
```python
from lib.create import create_proposal, create_review, create_insight
from lib.entities.review import ReviewType
from lib.session import get_provenance

# Always use create_* functions - they handle IDs, meta files, logging
proposal = create_proposal(
    title="My Proposal",
    description="Brief description",
    goal_id="2511-xxxxx",
    directory_name="my-proposal",
    provenance=get_provenance("Context"),
    provenance_why="Why creating this now",
    axioms="",  # Required - assumptions reviewers take as true
    constraints="",  # Required - hard requirements for success
    parent_proposal_id="2511-pX41J",  # REQUIRED: parent ID or None for top-level
)

# Reviews use <id>_review.md naming
from lib.api_config import get_model_config

critic_config = get_model_config("critic")
review = create_review(
    source_document="proposals/2511-xxxxx-name/name-proposal.md",
    review_content="...",
    review_type=ReviewType.SECOND_OPINION,
    provenance=get_provenance("Context"),
    provenance_why="Why reviewing this now",
    model=critic_config.model,
    verdict="fundamentally_flawed",
)
```

## Insights: Capturing Knowledge

**IMPORTANT**: Create insights frequently! When you discover something non-obvious, especially:
- Counterintuitive physics/chemistry findings
- "Gotchas" that would trip up others
- Surprising constraints or limitations
- Key design decisions with rationale
- Things that seem true but aren't (e.g., "oxide-free" assumption invalidated by CMP chemistry)

### When to Create Insights

Create an insight when:
1. A review identifies a fundamental issue (not just typos/formatting)
2. You discover something that contradicts initial assumptions
3. You find a clever solution to a hard problem
4. You learn something that would help future proposals in this domain
5. A user asks a clarifying question that reveals a common misconception

### Searching Existing Insights

Before creating a new insight, check if it already exists:

```python
# Search insights log for keywords
from pathlib import Path
import json

log_path = Path("agent-state/insights/log.jsonl")
for line in log_path.read_text().splitlines():
    insight = json.loads(line)
    if "keyword" in insight.get("content", "").lower():
        print(f"{insight['id']}: {insight['content'][:100]}...")
```

Or use grep:
```bash
grep -i "stick-slip\|friction\|alignment" agent-state/insights/log.jsonl
```

### Creating Insights

```python
from lib.session import get_provenance
from lib.create import create_insight

# Sessions auto-initialize on first use - no explicit init_session() needed!
insight = create_insight(
    content='Clear, specific insight. Include the "why" and any constraints.',
    provenance=get_provenance("How this was discovered"),
    provenance_why="Why this insight matters / when it would be useful",
    related_goals=["2511-xxxxx"],  # Link to relevant goals
    tags=[],  # Optional tags
    confidence=8,  # 0-9: how certain are you?
)
```

### Insight Quality Guidelines

**Good insight:**
> "CMP creates Cu oxide regardless of atmosphere because the slurry contains H₂O₂ - oxidation is required for the CMP mechanism. A Kr atmosphere does NOT prevent oxidation. Solution: add oxide strip step in Kr immediately after CMP."

**Bad insight:**
> "Cu can oxidize during processing."

The good insight is specific, explains *why*, and provides actionable guidance.
