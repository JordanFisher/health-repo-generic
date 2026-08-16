---
name: brainstorming
description: Explore a problem space broadly and creatively. Use when starting new exploration or need to generate many options.
---

# Brainstorming Skill

Explore a problem space broadly and creatively.

## Two Approaches Available

### 1. Autonomous Brainstorm Subagent (Recommended for Complex Problems)

For autonomous creative problem-solving, use the brainstorm subagent:

```python
Task(subagent_type="brainstorm", prompt="""
Problem: How can we reduce homocysteine levels given their genetic variants status?
Context: Current level is 11.8 umol/L, optimal is 6-8. Already on methylated B vitamins.
Goal ID: 2512-xxxxx
""")
```

The subagent will:
- Generate diverse ideas through creative problem-solving techniques
- Question and change assumptions systematically
- Search the local knowledge base for inspiration (required)
- Output a structured README with ideas ranked by promise

See `.claude/agents/brainstorm.md` for the full agent definition.

### 2. Interactive Brainstorming (This Skill)

Use this interactive approach when you want more control over the brainstorming process, need to guide exploration step-by-step, or want to involve human judgment at each stage.

## When to Use
- Starting investigation of a new area
- Need to canvas many possibilities
- Goal is divergent thinking, not convergence
- Exploring "what's possible" before "what's best"

## Process

### 1. Create Brainstorm Session
```python
from lib.create import create_brainstorm

brainstorm = create_brainstorm(
    title="<Biomarker> Reduction Strategies",
    description="Explore approaches to <goal> beyond the first-line drug class",
    goal_id="2512-00002",
    directory_name="lpa-reduction",
    parent_directory="brainstorming/cardiovascular",  # Optional nesting
)
print(f"Created brainstorm: {brainstorm.id}")
print(f"Directory: {brainstorm.directory_path}")
```

### 2. Check Prior Insights FIRST

Before diving deep, **always check what we already know**:

```python
from scripts.review_insights import find_relevant_insights

# Check for relevant prior work
insights = find_relevant_insights(context="your brainstorm topic here")
for i in insights[:5]:
    print(f"[{i['id']}] {i['content'][:100]}...")
```

This prevents:
- Reinventing the wheel
- Missing connections to prior research
- Repeating mistakes already documented

**When stuck on a hard problem**, run this again with specific context.

### 3. Explore Broadly
During brainstorming:
- **Be creative**: Generate many ideas, even wild ones
- **Be critical**: Use the review skill to test ideas
- **Research**: Read papers, search the web
- **Document**: Write ideas to scratch files
- **When stuck**: Use `review-insights` with problem-specific context

### 4. Use Supporting Skills
```python
# Log insights as you discover them
from lib.create import create_insight
insight = create_insight(
    content="<Supplement> may help but has <side effect>; <alternative form> is safer",
    related_goals=["2512-00002"],
    tags=["lpa", "supplements"],
)

# Log questions that arise
from lib.create import create_question
question = create_question(
    question="What dose of <supplement> is effective without side effects?",
    tags=["lpa", "niacin"],
)
```

### 5. Periodic External Review
Occasionally invoke the review skill for external perspective:
- "Help me think outside the box on <health goal>"
- "What am I missing in this supplement interaction analysis?"
- "Challenge my assumptions about B vitamin dosing"

### 6. Sub-brainstorming
If you hit a hard problem, create nested brainstorm:
```python
sub_brainstorm = create_brainstorm(
    title="Fish Oil vs EPA-Only Options",
    description="Compare mixed EPA/DHA fish oil vs pure EPA (Vascepa-like)",
    goal_id="2512-00003",
    directory_name="fish-oil-options",
    parent_directory=brainstorm.directory_path,
)
```

### 7. Complete When Done
```python
# Load and update brainstorm
from pathlib import Path
from lib.entities.brainstorm import Brainstorm
from lib.storage.yaml_store import load_entities, save_entities

path = Path("agent-state/brainstorms/active.yaml")
brainstorms = load_entities(path, Brainstorm)
bs = next(b for b in brainstorms if b.id == brainstorm.id)
bs.complete()
save_entities(path, brainstorms)
```

## Simulation & Analysis Code

When exploring complex dynamics (dose-response, timing, cumulative exposure), **write simulation code**:

```python
# Create simulation code in the brainstorm directory
# e.g., brainstorming/cv-risk/sim/risk_model.py

# Structure:
# brainstorming/<topic>/
#   sim/
#     __init__.py
#     model.py        # Core simulation logic
#     test_model.py   # Tests for correctness
#     run_scenarios.py # Scenario runner
#     results/        # Output data/plots
```

**Best practices:**
- Keep simulation code local to brainstorm directory (not in lib/)
- Write tests to validate model correctness
- Use review skill for code review before trusting results
- Document assumptions clearly in code comments
- Generate plots/tables for key findings

### Tri-Brainstorm (Multi-Model Ideation)
```bash
# Get ideas from all 3 models + Claude synthesis
uv run python scripts/tri_brainstorm.py brainstorms/2602-xxx/README.md
uv run python scripts/tri_brainstorm.py document.md --prompt "What supplements target <biomarker>?"
```

### Code Review with External Review
```python
from lib.second_opinion import get_second_opinion

# Review simulation code for correctness
code = Path("brainstorming/topic/sim/model.py").read_text()
critique = get_second_opinion(
    document=code,
    context="Python simulation code for dose-response modeling. Check for bugs, incorrect math, unrealistic assumptions."
)
```

## Output Artifacts
- `scratch/` - Exploratory notes, calculations
- `sim/` - Simulation code, tests, results
- `README.md` - Summary of exploration
- Ideas logged as insights
- Questions logged for follow-up
- May produce proposals if ready to converge

## Review Requirements

Brainstorms require **3-4 review passes** before completion:

1. **Pass 1 - Self-critique**: Initial review by creating agent
2. **Pass 2 - Second opinion**: External model review (Gemini)
3. **Pass 3 - Post-revision review**: Review after addressing feedback
4. **Pass 4 (optional)**: Additional review if significant changes

### Using Tracked Reviews

```python
from lib.second_opinion import critique_with_tracking

# Auto-saves to reviews/ with sequential numbering and metadata
critique_text, saved_path = critique_with_tracking(
    file_path="brainstorming/topic/README.md",
    context="Brainstorm on cardiovascular risk reduction approaches",
    semantic_hint="initial-review",  # e.g., "safety-concerns", "scope-check"
)
# Creates: brainstorming/topic/reviews/001-second-opinion-initial-review.md
```

### Document Metadata

Create a `.meta.yaml` file when starting a brainstorm:

```python
from lib.document_utils import create_meta_yaml
from lib.entities.document_metadata import DocType, DocProvenance

create_meta_yaml(
    doc_path="brainstorming/topic/README.md",
    doc_type=DocType.BRAINSTORM,
    provenance=DocProvenance.BRAINSTORM,
    provenance_why="Exploring approaches to optimize cardiovascular outcomes",
    summary="Brainstorm on <goal>. Explores drug classes, lifestyle, novel therapies.",
    search_index=["lpa reduction", "cardiovascular optimization", "pcsk9 inhibitors"],
)
```

## Cross-Referencing

Always use explicit links when referencing other documents:

```markdown
See [dose-response analysis](sim/FINDINGS.md#key-results) for detailed simulation results.
This builds on [sleep-quality brainstorm](../sleep-quality/README.md#problem-statement).
Reference: [DoseParams class](sim/model.py:15)
```

Format: `[description](path/to/file.md#section-header)` or `[description](path/to/file.py:line)`

## Important
- Brainstorming is about breadth, not depth
- Document rejected ideas too (they're valuable context)
- Use review skill to stress-test ideas early
- Don't converge too fast - explore the space
- It's okay for brainstorming to not produce a clear answer
- **Complete 3+ review passes before marking brainstorm complete**
