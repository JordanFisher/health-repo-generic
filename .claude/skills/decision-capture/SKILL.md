---
name: decision-capture
description: Log decisions with rationale and alternatives considered. Use when making significant choices that should be tracked.
---

# Decision Capture Skill

Log decisions with rationale and alternatives.

## When to Use
- Making a significant technical choice
- Choosing between approaches
- Ruling out options
- Any decision worth documenting for future reference

## Usage

### Capture a Decision
```python
from lib.create import create_decision
from lib.entities.decision import Reversibility

decision = create_decision(
    decision="Start <Drug A> as the primary agent rather than <Drug B>",
    rationale="Better clinical trial data for the target outcome, more dosing flexibility.",
    alternatives=[
        ("<Drug B>", "Similar efficacy but less outcome data, slightly different dosing"),
        ("Inclisiran", "Newer siRNA approach, less long-term safety data"),
        ("<Alternative approach>", "Would delay addressing the primary risk factor"),
    ],
    implications=[
        "Need to monitor for injection site reactions",
        "Will need insurance pre-authorization",
        "Expect <X>% reduction in <primary marker>, <Y>% in <secondary marker>",
    ],
    reversibility=Reversibility.EASY,  # Can switch medications
    related_goals=["2512-00002"],
    tags=["pcsk9i", "cardiovascular"],
)
print(f"Logged decision: {decision.id}")
```

### Reversibility Levels
- `IRREVERSIBLE`: Can't undo (e.g., public announcement, major capital purchase)
- `COSTLY`: Can reverse but significant effort/cost
- `EASY`: Can change with minimal impact

## Important
- Always document alternatives considered
- Include WHY alternatives were rejected
- Think through implications
- Link to related goals
- Be honest about reversibility
- Decisions close branches - document them before they fade from memory
