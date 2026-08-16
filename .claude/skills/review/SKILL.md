---
name: review
description: Get critical review of proposals, brainstorms, or ideas. Supports tri-review (all 3 models + aggregation), single-provider second opinions, and self-critique.
---

# Review Skill

Get critical review of proposals, brainstorms, or ideas. This skill provides:
- **Tri-review** (recommended): All 3 models review in parallel, then Claude aggregates with "Critique of Critiques"
- **Single second opinion**: Quick review from one external model
- **Self-critique**: Quick internal review to find weaknesses

## When to Use

| Situation | Mode |
|-----------|------|
| Before finalizing proposal | Tri-review |
| High-stakes decision | Tri-review |
| Challenge assumptions | Tri-review |
| Early idea testing | Self-critique |
| Draft review before sharing | Self-critique |
| Quick sanity check | Single second opinion |
| Re-review after minor edits | Single second opinion |

## Usage

### Tri-Review (Recommended for Important Documents)

Runs Claude, GPT, and Gemini in parallel, then Claude aggregates all three reviews with critical analysis:

```bash
# Standard health protocol review
uv run python scripts/tri_review.py proposals/2512-xxx/proposal.md

# With context
uv run python scripts/tri_review.py proposal.md --context "V4.0 post-genetics update"

# Brainstorming mode (synthesizes ideas instead of critiquing)
uv run python scripts/tri_review.py document.md --mode synthesis

# Custom prompt
uv run python scripts/tri_review.py document.md --custom-prompt "Evaluate drug interactions"

# Skip aggregation (just 3 individual reviews)
uv run python scripts/tri_review.py proposal.md --no-aggregate

# Dry run
uv run python scripts/tri_review.py proposal.md --dry-run
```

**Outputs:**
- `reviews/tri-reviews-TIMESTAMP.yaml` — Individual reviews from all 3 models
- `reviews/tri-aggregation-TIMESTAMP.md` — Claude's aggregated synthesis with "Critique of Critiques"

### Tri-Brainstorm

Wrapper for brainstorming mode — 3 models generate ideas, Claude synthesizes:

```bash
uv run python scripts/tri_brainstorm.py brainstorms/2602-xxx/README.md
uv run python scripts/tri_brainstorm.py document.md --prompt "What supplements target <biomarker>?"
```

### Single Second Opinion (Lightweight)

For quick reviews from a single provider:

```bash
# Default: Gemini
uv run python scripts/second_opinion.py proposals/2512-xxx/proposal.md

# GPT 5.2
uv run python scripts/second_opinion.py proposal.md --provider gpt

# Claude (different perspective from primary)
uv run python scripts/second_opinion.py proposal.md --provider claude
```

### Self-Critique (Internal)

Ask Claude to critically evaluate:
```
Please critique this approach to homocysteine reduction:
[content]

Focus on:
1. Evidence quality
2. Drug/supplement interactions
3. What assumptions am I making that might be wrong?
```

### Programmatic Usage

```python
# Tri-review (preferred for proposals)
from scripts.tri_review import run_tri_review

result = run_tri_review(
    "proposals/2512-xxx/proposal.md",
    context="V4.0 post-genetics update",
)
# result["reviews"] = {"claude": "...", "gpt": "...", "gemini": "..."}
# result["aggregation"] = "Claude's synthesis..."

# Single second opinion (lightweight)
from lib.second_opinion import get_second_opinion, critique_with_tracking

critique = get_second_opinion(
    document="...",
    context="Proposal for PCSK9i therapy",
    provider="google",
)

# With full tracking (creates review entity)
critique_text, saved_path = critique_with_tracking(
    file_path="proposals/2512-xxx/proposal.md",
    context="Review of cardiovascular intervention proposal",
    hint="initial_review",
    provider="openai",
)
```

## Review Workflow

### Early Stage (Self-Critique)
1. Write initial draft
2. Ask Claude for self-critique
3. Iterate on feedback
4. Log significant findings as insights

### Before Finalization (Second Opinion)
1. Run second opinion from at least one external provider
2. For high-stakes decisions, get opinions from multiple providers
3. Look for consensus (high confidence) vs disagreement (needs investigation)
4. Integrate feedback or document why not

### Logging Findings

```python
from lib.create import create_insight, create_question

# Log significant critique findings
insight = create_insight(
    content="Review identified B vitamin over-methylation as risk - high-dose methylfolate may cause anxiety/insomnia",
    related_goals=["2512-00002"],
    tags=["genetics", "risk"],
    confidence=6,
)

# Log new questions raised
question = create_question(
    question="What are signs of over-methylation and how to manage dosing?",
    priority=2,
    tags=["genetics", "methylation"],
)
```

## Critique Focus Areas

All reviews (self and external) evaluate:

1. **Evidence quality** - Level A-E, RCT vs observational vs mechanistic
2. **Drug/supplement interactions** - Checked against current stack
3. **Personalization** - Does it apply to the user's specific profile (see `PROFILE.md`)?
4. **Safety** - Side effects, contraindications, monitoring
5. **Specificity** - Dosing, timing, expected outcomes
6. **Alternatives** - Are there better-evidenced options?

## Provider Differences

| Provider | Strengths | Best For |
|----------|-----------|----------|
| **Gemini** | Extended thinking, strong reasoning | Complex proposals, deep analysis |
| **GPT** | High reasoning effort mode, pragmatic | Clinical decisions, guideline compliance |
| **Claude** | Different perspective from primary | Catching blindspots |

## Important

- External reviews include the user's full health profile automatically
- Critique early and often - cheaper to find problems early
- Don't be defensive - critique is a gift
- For high-stakes decisions, get 2+ external opinions
- Document disagreements between providers - they reveal uncertainty
