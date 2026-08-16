---
name: insight-capture
description: Log insights and realizations with full provenance. Use when you discover something non-obvious worth preserving.
---

# Insight Capture Skill

Log insights and realizations with full provenance.

## When to Use
- You have a realization worth preserving
- You learn something new about the problem domain
- You identify a pattern or connection
- You discover something unexpected

## Usage

### Capture an Insight
```python
from lib.create import create_insight
from lib.entities.base import Provenance

insight = create_insight(
    content="Multi-beam e-beam systems face electron-electron repulsion limits that scale quadratically with beam density",
    related_goals=["2511-00002", "2511-00003"],
    related_questions=["q-123"],  # If this answers a question
    tags=["ebeam", "parallel", "physics"],
    confidence=7,  # 0-9 scale, 7 = well supported
    provenance=Provenance(
        conversation_id="conv-2511-abc",
        context_summary="Discovered while researching multi-beam systems",
        full_log_path="logs/conversations/2511-abc-full.md",
    ),
)
print(f"Logged insight: {insight.id}")
```

### Provenance is Valuable
Always include provenance when possible:
- `conversation_id`: Unique ID for this conversation/session
- `context_summary`: 1-2 sentences on how this insight emerged
- `full_log_path`: Where to find the full conversation

### Confidence Scale
- 0-2: Speculative, needs verification
- 3-4: Plausible but uncertain
- 5-6: Reasonable confidence
- 7-8: Well supported
- 9: Proven/verified

## Important
- Insights are append-only (written to JSONL)
- Capture insights immediately - don't wait
- Link to related goals and questions
- Use appropriate confidence levels
- Tag consistently for future searchability
