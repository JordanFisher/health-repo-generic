---
name: question-capture
description: Log open questions for later resolution. Use when you identify uncertainties that need investigation.
---

# Question Capture Skill

Log open questions for later resolution.

## When to Use
- You encounter an uncertainty
- You need information you don't have
- You identify a knowledge gap
- You wonder about something worth tracking
- **Follow-up prompts** - things to check on with the user later (tag with `follow-up`)

## Follow-Up Question Examples

Use open questions to track things to ask the user about in future sessions:

**Status checks (did they start something?):**
- "Has the user started <intervention> yet? Track for <expected effect>."
- "Has the user bought immediate-release niacin yet?"
- "Did the user switch to lower methylfolate dose (500mcg)?"
- "Has the user scheduled the carotid ultrasound?"

**Outcome checks (did it work?):**
- "Did the lower methylfolate dose improve sensitivity?"
- "Has insomnia resolved since stopping creatine?"
- "Is it time to retest homocysteine? (after Feb 2026)"

**Food/supplement uncertainty:**
- "Is the user currently eating X?" (if discussed but unclear if adopted)
- "Is the user taking supplement Y?" (if recommended but not confirmed started)
- "What dose/frequency is the user using for Z?"

**Before adding a question:**
- Check `uv run python scripts/google_tasks.py list Health` for existing tasks
- If unsure whether the user has started something, ask them directly
- Add to Google Tasks for actionable items: `uv run python scripts/google_tasks.py create Health "Task"`

Tag with `follow-up` so they surface at session start.

## Usage

### Capture a Question
```python
from lib.create import create_question
from lib.entities.base import Provenance

question = create_question(
    question="What is the optimal B12 form for their genetic variants?",
    priority=2,  # 1 (urgent) to 5 (can wait)
    tags=["genetics", "b12", "methylation"],
    provenance=Provenance(
        conversation_id="2512-session-id",
        context_summary="Discussing B12 supplementation options",
        full_log_path="n/a",  # Use n/a if no formal log exists
    ),
    provenance_why="Need to decide which B12 form for the user's protocol",
)
print(f"Logged question: {question.id}")
```

### Follow-Up Question Example
```python
question = create_question(
    question="Has the user started <intervention>? Track for <side effects>.",
    priority=3,
    tags=["<topic>", "<intervention>", "follow-up"],  # Note: follow-up tag
    provenance=Provenance(
        conversation_id="2512-methylation",
        context_summary="Discussed <topic> and <intervention>",
        full_log_path="n/a",
    ),
    provenance_why="<Intervention> has a known risk; need to monitor when the user starts it",
)
```

### Mark Question Answered
```python
from pathlib import Path
from lib.entities.question import Question
from lib.storage.yaml_store import load_entities, save_entities

questions_path = Path("agent-state/questions/open.yaml")
questions = load_entities(questions_path, Question)

q = next(q for q in questions if q.id == "some-id")
q.answer("insight-id-that-answers")  # Link to the answer

save_entities(questions_path, questions)
```

### Defer a Question
```python
q.defer("Will revisit after completing throughput analysis")
save_entities(questions_path, questions)
```

## Priority Guidelines
- 1: Blocking progress on current goal
- 2: Important for current work
- 3: Should know eventually
- 4: Nice to know
- 5: Curiosity / low priority

## Follow-Up Question Workflow

1. **Create the question** with `follow-up` tag when you identify something to check later
2. **At session start**, open questions are visible in CLAUDE.md - check for relevant follow-ups
3. **Ask the user** about any applicable follow-up questions
4. **When answered**, mark the question as answered and log the response appropriately:
   - Symptom reports → `log_observation()` in relevant running note
   - Test results → `log_test_result()`
   - Simple yes/no → just close the question
5. **Close the question** using `q.answer()` to mark it resolved

## Important
- Don't let questions disappear - capture them
- Use `follow-up` tag for things to ask the user later
- Update status when answered - don't leave stale questions
- The answer usually gets logged elsewhere (observation, insight, etc.) - the question just tracks that we asked
