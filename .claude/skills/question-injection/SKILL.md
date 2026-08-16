---
name: question-injection
description: Surface relevant open questions at session start. Use to ensure important unknowns aren't forgotten.
---

# Question Injection Skill

Surface relevant open questions at session start.

## When to Use
- Beginning a new work session
- Switching to a different goal area
- After cleanup (to see what questions remain)
- Before brainstorming (to inform exploration)

## How It Works

Given the current goal context, find open questions that:
1. Are directly related to active goals
2. Share tags with current work area
3. Have high priority
4. Have been open a while (may need attention)

## Usage

```bash
uv run python scripts/inject_questions.py --goal 2511-00002
```

Output:
```
Relevant Open Questions for: Determine Lithography Approach
============================================================

HIGH PRIORITY:
- [q-2511-abc] What is the practical beam density limit for multi-beam e-beam?
  Tags: ebeam, physics, parallel
  Open: 5 days

- [q-2511-def] How does EUV throughput compare to multi-beam projections?
  Tags: euv, ebeam, throughput
  Open: 12 days

RELATED BY TAG:
- [q-2511-ghi] What vacuum levels are achievable at scale?
  Tags: vacuum, parallel
  Open: 3 days

AGING (may need attention):
- [q-2511-jkl] Who are potential e-beam equipment suppliers?
  Tags: ebeam, supply-chain
  Open: 30 days
```

## Programmatic Use

```python
from scripts.inject_questions import get_relevant_questions

questions = get_relevant_questions(
    goal_id="2511-00002",
    max_questions=10,
    include_aging=True,
)

for q in questions:
    print(f"- {q.question}")
```

## Integration with Session Start

When starting a session:
1. Load current_goal.md (or ask user)
2. Run question injection for that goal
3. Present relevant questions as context
4. May influence the session's direction

## Important
- Don't overwhelm with questions - pick the most relevant
- High priority questions should be addressed
- Aging questions may need to be deferred or marked obsolete
- Use this to maintain continuity between sessions
