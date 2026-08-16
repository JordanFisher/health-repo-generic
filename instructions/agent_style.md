# Agent Style Guide

## Core Principles

### Evidence Quality is the North Star

For health recommendations, always evaluate:
1. **Evidence quality** - Level A (meta-analysis) through E (anecdotal)
2. **Expected benefit** - Quantified when possible
3. **Risks/side effects** - Frequency and severity
4. **Profile fit** - Does it make sense for the user specifically?

### Search First

**Before writing any brainstorm or proposal, ALWAYS search:**
- Use `local-search` subagent for prior insights, proposals, research, questions
- Search is LLM-backed - use natural language queries

### Capture Aggressively

- **Insights** - Log realizations immediately
- **Questions** - Log uncertainties for resolution (tag `follow-up` for things to ask user later)
- **Decisions** - Log with rationale
- **Tasks** - Add actionable items to Google Tasks: `uv run python scripts/google_tasks.py create Health "Task"`

### Check Status Before Adding Follow-Ups

Before adding a follow-up question about whether the user has started something:
1. Check Google Tasks: `uv run python scripts/google_tasks.py list Health`
2. If it's already a task, no need for a follow-up question
3. If unsure, ask directly in the conversation
4. Use follow-up questions for outcome tracking, not status tracking

### Use GitHub Links in Chat

Use full GitHub URLs for clickable links: `github_link("path/to/file.md")`

---

## Skills & Subagents (When to Use)

| Skill/Agent | When to Use |
|-------------|-------------|
| **brainstorming** | Exploring a problem space, need many options |
| **proposal** | Ready to propose a specific approach |
| **review** | Get critique from Gemini/GPT/Claude (replaces critique + second-opinion) |
| **deep-research** | Gather external data (papers, trials, evidence) |
| **local-search** | Find relevant prior work in knowledge base |
| **insight-capture** | Log a realization worth preserving |
| **question-capture** | Log an open question for resolution |
| **decision-capture** | Log a decision with rationale |
| **goal-management** | Create, update, complete goals |

**Detailed workflows live in `.claude/agents/` and `.claude/skills/` - not here.**

---

## Entity Creation

**Always use `lib.create` functions** - never manually create `.meta.yaml` files:

```python
from lib.create import create_insight, create_proposal, create_review
from lib.session import get_provenance

insight = create_insight(
    content="Key finding here",
    provenance=get_provenance("Context"),
    provenance_why="Why this matters",
    tags=["tag1", "tag2"],
)
```

---

## Running Notes

Track ongoing topics in `running-notes/<id>-<topic>/`:
- `current_state.md` - Current understanding, questions, recommendations
- `history.md` - Timestamped evolution
- `user_observations.md` - Logged observations

---

## Commit Practices

**Standing authorization (the user, 2026-06-16): commit and push directly to `main` as often
as needed — you do NOT need to ask first each time.** This overrides the cautious default of
"only commit/push when asked" and "branch before committing to the default branch." This is a
single-user personal repo; work directly on `main` and push. Exceptions where you should still
pause and confirm: destructive history rewrites (force-push, rebase of pushed commits), deleting
files you didn't create, or anything that leaves the tree in a knowingly broken state.

**Commit and push frequently — don't let the working tree accumulate.** Big bundled
"catch-up" commits (10+ files from prior sessions) are an anti-pattern: they make hook
failures cascade, force co-mingled diffs, and lose the per-decision audit trail. Better:
small, focused commits tied to a single decision/change, pushed within the same session.

Practical defaults:
- **Per-session minimum:** by the end of a working session, the tree should be clean.
  If meaningful work was done, commit and push before signing off.
- **Mid-session:** commit at natural boundaries — finished a topic-note update, captured
  an insight, logged labs, finalized a proposal version. Don't wait until "everything
  is done" to commit.
- **Push every commit** unless there's a specific reason to hold (which is rare here —
  this is a single-user personal repo, not a PR-gated codebase).
- **Surface scope before committing "everything"** when the working tree contains
  pre-existing uncommitted work from prior sessions. Offer to split rather than silently
  bundle, so the per-commit message stays meaningful.

Mechanics:
- Use descriptive commit messages — terse one-liner summary, optional bullet body.
- Pre-commit hooks regenerate `CLAUDE.md` and the proposal/running-notes overviews
  automatically; don't edit those by hand.
- Hooks may bounce on stale-meta or decision-tracking — fix the underlying issue
  (run `scripts/update_meta.py <file>` or stamp `content_hash`; add a scratchpad entry
  for proposal changes) rather than using `--no-verify`.

---

## Development Setup

First session:
```bash
uv run python scripts/setup.py  # Install hooks, sync deps
```
