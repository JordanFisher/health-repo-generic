---
name: review-insights
description: Surface relevant prior insights when working on a problem. Use to check what we already know before diving in.
---

# Review Insights Skill

Surface relevant prior insights when working on a problem using Claude as a semantic search engine.

## When to Use

- **Starting a brainstorm or proposal** - Check what we already know
- **Hitting a hard problem** - Prior work may have relevant insights
- **Feeling stuck** - Similar problems may have been explored before
- **Before concluding something is impossible** - Check if we've solved related issues

**Use this skill proactively.** Don't reinvent the wheel or miss connections to prior work.

## How It Works

This skill uses the **Claude Agent SDK** for semantic relevance matching:

1. All insights are loaded and formatted into a numbered list
2. Your context is placed at the top of the prompt
3. Claude (via `claude-agent-sdk`) reviews all insights and identifies which are relevant
4. Results are returned ranked by relevance

This approach uses LLM intelligence for semantic understanding rather than keyword matching,
which finds connections that simple text search would miss.

See: https://docs.claude.com/en/docs/agent-sdk/python

## Usage

### Command Line

```bash
uv run python scripts/review_insights.py --context "poor sleep despite good sleep hygiene"
uv run python scripts/review_insights.py --context "magnesium timing" --limit 10
uv run python scripts/review_insights.py --context "e-beam cost reduction" --verbose
```

### Programmatic

```python
from scripts.review_insights import find_relevant_insights

# By context (Claude identifies semantically relevant insights)
insights = find_relevant_insights(
    context="lipid lowering strategies",
    limit=10,
)

for insight in insights:
    print(f"#{insight['relevance_rank']} [{insight['id']}] {insight['content'][:100]}...")
    print(f"  Tags: {', '.join(insight['tags'])}")
    print(f"  Confidence: {insight['confidence']}")
    print()
```

## Output Example

```
Relevant Insights for: "lipid lowering strategies"
=========================================================

#1 [2511-5T3fK] Absorption saturates above ~400mg in a single dose, so
    cumulative histamine load matters more than any single meal...
    Tags: diet, mechanism, risk
    Confidence: 7

#2 [2511-HFrWE] Sleep debt compounds the effect rather than causing it outright
    dissipation. Every 10°C junction temperature increase causes 1.2% clock...
    Tags: sleep, risk
    Confidence: 6

#3 [2511-BXkn8] Absorption differs markedly between supplement forms -
    xy-planar differs from z-normal due to copper-filled vias...
    Tags: supplements, mechanism
    Confidence: 7

Total: 5 relevant insights found
```

## Integration with Brainstorming/Proposals

When using the brainstorming or proposal skills:

1. **At start**: Run `review_insights` with your topic to see prior work
2. **When stuck**: Run with specific problem context
3. **Before concluding impossible**: Check for related solutions
4. **Reference insights**: Link to relevant insight IDs in your document

Example workflow:
```python
# Starting a brainstorm on sleep issues
insights = find_relevant_insights(context="lipid lowering strategies")

# Found relevant prior work!
# [2511-5T3fK] Absorption saturates above ~400mg in a single dose...
# [2511-HFrWE] Sleep debt compounds the effect rather than causing it...

# Reference these in your brainstorm document
```

## Important

- **Don't skip this step** - We have 80+ insights that may save you hours
- **Describe context naturally** - Claude understands semantic meaning, not just keywords
- **Low confidence insights** (≤5) may still be useful leads
- **Check provenance** - Some insights have full conversation logs
- **Requires Claude Agent SDK** - Install via `uv add claude-agent-sdk`
