---
name: cleanup
description: Find and fix stale, conflicting, or orphaned entities. Use for periodic maintenance or before major planning sessions.
---

# Cleanup Skill

Find and fix stale, conflicting, or orphaned entities.

## When to Use
- Periodic maintenance (weekly recommended)
- Before major planning sessions
- When entity counts seem high
- After completing major goals

## What to Check

### Stale Entities
- Questions open > 30 days with no activity
- Goals paused > 60 days
- Insights with low confidence not reviewed

### Orphaned Entities
- Goals with parent_id pointing to deleted goals
- Insights linked to deleted goals
- Tags not used by any entity

### Conflicts
- Duplicate or near-duplicate questions
- Goals with contradictory descriptions
- Insights that contradict decisions

### Completeness
- Goals marked complete but with open sub-goals
- Answered questions without answer_ref
- Decisions without rationale

## Usage

Run cleanup check:
```bash
uv run python scripts/cleanup_check.py
```

This produces a report:
```
Cleanup Report - 2025-11-26
===========================

STALE ENTITIES:
- Question q-2511-abc: "What is beam density limit?" - Open 45 days

ORPHANED:
- Goal 2511-xyz has parent 2511-deleted (not found)

CONFLICTS:
- Question q-2511-123 similar to q-2511-456

INCOMPLETE:
- Goal 2511-00002 marked complete but has 2 open sub-goals

UNUSED TAGS:
- "x-ray" - not used by any entity
```

## Fixing Issues

### Archive Stale Questions
```python
from pathlib import Path
from lib.entities.question import Question
from lib.storage.yaml_store import load_entities, save_entities

open_path = Path("agent-state/questions/open.yaml")
archive_path = Path("agent-state/questions/archive.yaml")

questions = load_entities(open_path, Question)
archive = load_entities(archive_path, Question)

# Move stale to archive
stale = [q for q in questions if is_stale(q)]
for q in stale:
    q.mark_obsolete()
    archive.append(q)
    questions.remove(q)

save_entities(open_path, questions)
save_entities(archive_path, archive)
```

### Fix Orphaned Goals
Either re-parent or delete:
```python
# Re-parent to top level
goal.parent_id = None
# Or mark for deletion
```

### Merge Duplicates
Keep the better one, update references to point to it.

## Important
- Run regularly to keep state clean
- Review before acting - some "stale" items may just need attention
- Cleanup is a good time to also run question-injection
- Commit cleanup changes with clear message
