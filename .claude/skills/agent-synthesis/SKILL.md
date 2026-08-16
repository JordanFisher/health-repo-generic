---
name: agent-synthesis
description: Rebuild CLAUDE.md from state files. Use after modifying goals, tags, or instruction files.
---

# Agent Synthesis Skill

Rebuild CLAUDE.md from state files.

## When to Use
- After creating or modifying goals
- After creating or modifying tags
- After significant insight distillation
- Automatically called by commit hooks when relevant files change

## What Gets Synthesized

CLAUDE.md is built from:

**From `instructions/`:**
1. `prompt.md` - Top-level system prompt (health-repo identity)
2. `tracking_overview.md` - Tracking system overview
3. `agent_style.md` - Agent behavior guide
4. `code_style.md` - Coding standards
5. `writing_style.md` - Documentation standards

**From `agent-state/`:**
1. `goals/top-level.yaml` - Goal hierarchy
2. `tags/canonical.yaml` - Tag definitions
3. `questions/open.yaml` - High-priority open questions

## Usage

Run the synthesis script:
```bash
uv run python scripts/synthesize_agent.py
```

Or programmatically:
```python
from scripts.synthesize_agent import synthesize_claude_md
synthesize_claude_md()
```

## Output Structure

```markdown
# Health-Repo System Prompt
[From instructions/prompt.md - identity and role]

---
*Auto-generated timestamp*

# Health-Repo Tracking System Overview
[From instructions/k_tracking_overview.md]

## Current Goals
[Dynamic from agent-state/goals/]

## Canonical Tags
[Dynamic from agent-state/tags/]

## Open Questions
[Dynamic from agent-state/questions/]

## Agent Behavior
[Condensed from instructions/agent_style.md]

## Code Style
[Summary + link to instructions/code_style.md]

## Writing Style
[Summary + link to instructions/writing_style.md]

## Skills Quick Reference
[Table of available skills]
```

## Important
- CLAUDE.md is auto-generated - never edit directly
- Pre-commit hooks regenerate it when `instructions/` or `agent-state/goals/tags` change
- The file is committed so Claude Code loads it automatically on session start
- To modify the system prompt, edit `instructions/prompt.md`
