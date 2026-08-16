# Skills & Subagents Overview

Quick reference for when and how to use health-repo's skills and subagents. Detailed prompting is in `.claude/agents/` - keep this file slim.

## Core Workflow

1. **Research** → 2. **Brainstorm** → 3. **Proposal** → 4. **Review** → 5. **Decision**

## Subagents (via Task tool)

| Subagent | When to Use | Invocation |
|----------|-------------|------------|
| `brainstorm` | Explore problem space, generate creative options | `Task(subagent_type="brainstorm", prompt="Problem: ... Context: ...")` |
| `deep-research` | Gather external data (papers, trials, evidence) | `Task(subagent_type="deep-research", prompt="Query: ... Context: ...")` |
| `local-search` | Find relevant prior work in knowledge base | `Task(subagent_type="local-search", prompt="Find ... related to ...")` |
| `polish` | Transform review-laden proposal into clean doc | `Task(subagent_type="polish", prompt="Draft: ... Decisions: ...")` |

**Key principle**: Detailed instructions live in `.claude/agents/<name>.md`. Pass only context-specific info in the prompt.

## CLI Scripts

### Search & Discovery
```bash
# Search knowledge base
uv run python scripts/local_search.py --query "cardiovascular risk"

# Gemini grounded web search (can access Reddit, forums, etc.)
uv run python scripts/gemini_search.py "What do Reddit users say about pomegranate extract?"
uv run python scripts/gemini_search.py --query "PCSK9 inhibitor patient experiences" --json

# Get relevant goals
uv run python scripts/get_relevant_goals.py --context "<health goal>"

# Surface related insights
uv run python scripts/review_insights.py --context "supplement interactions"
```

### Review & Critique
```bash
# Tri-review: all 3 models in parallel + Claude aggregation (RECOMMENDED)
uv run python scripts/tri_review.py proposals/2512-xxx/proposal.md
uv run python scripts/tri_review.py proposal.md --context "V4.0 post-genetics"

# Tri-brainstorm: 3 models brainstorm + synthesis
uv run python scripts/tri_brainstorm.py brainstorms/2602-xxx/README.md

# Single-provider review (lightweight alternative)
uv run python scripts/second_opinion.py proposals/2512-xxx/proposal.md
uv run python scripts/second_opinion.py proposal.md --provider gpt

# Self-critique (Claude)
uv run python scripts/self_critique.py proposals/2512-xxx/proposal.md
```

### Lab Data (Function Health)
```bash
# Pull the user's labs (the user runs sync — needs their password; tokens then cache):
#   node tools/<your-fh-cli>/dist/cli.js sync  (supply your own; see the skill)
# Extract full biomarker trends from the synced data (CLI's own export is lossy):
uv run python scripts/function_health_export.py --latest
uv run python scripts/function_health_export.py --trends --markers "ldl,ferritin,tsh"
# Full workflow + API-drift troubleshooting → /function-health skill;
# the sync tool is NOT shipped with this template -- see the /function-health skill
```

### Session Management
```bash
# Initialize brainstorm
uv run python scripts/brainstorm.py init --title "..." --name "..." --query "..."

# Initialize deep research
uv run python scripts/deep_research.py init --title "..." --name "..." --query "..."

# Initialize polish session
uv run python scripts/polish.py init --proposal "..." --decisions '{...}'
```

## Skills (Slash Commands)

| Command | Purpose |
|---------|---------|
| `/onboarding` | **START HERE on a fresh clone.** Walks through API keys + an interview to fill in the profile, goals, protocol, and first running notes. |
| `/proposal` | Create structured health proposal |
| `/review` | Self-critique or external second opinion (Gemini/GPT/Claude) |
| `/insight-capture` | Log a realization |
| `/question-capture` | Log an open question |
| `/decision-capture` | Record decision with rationale |
| `/function-health` | Pull Function Health labs + extract biomarker trends + log to notes. The skill covers the sync→extract→log workflow and API-drift troubleshooting. |

## Best Practices

1. **Search first** - Check what exists before creating new
2. **Research before recommending** - Evidence-based, always
3. **3+ review passes** - Proposals need iteration before finalization
4. **Check interactions** - Always verify supplement/drug interactions
5. **Personalize** - Generic advice is insufficient for the user's profile
