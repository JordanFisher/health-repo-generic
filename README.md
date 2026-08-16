# Health Repo — Template

A personal health research and optimization system, driven by an AI agent (Claude Code).

This is a **clean template**: all machinery, none of anyone's health data. Fork it, fill in
your profile, and it becomes your own long-term health knowledge base.

## What this actually is

A repo where an agent keeps durable memory about *one person's* health, so that every
conversation starts with full context instead of from zero. It handles:

- **Symptom & observation tracking** — timestamped, routed to the right topic note
- **Research** — literature review with explicit evidence grading
- **Proposals** — structured recommendations with mechanisms, dosing, risks, interactions
- **Multi-model review** — the same proposal critiqued by Claude, GPT, and Gemini, then
  synthesized (agreement = higher confidence; disagreement = something to investigate)
- **Lab tracking** — biomarker trends over time rather than isolated snapshots

The core idea: **generic health advice is weak advice.** A recommendation that accounts
for your genotype, your current stack, and your actual biomarker trend is a different
thing from one that doesn't. That only works if the context is written down.

## Setup

### 1. Install

```bash
uv sync
pre-commit install     # optional but recommended -- keeps metadata in sync
```

### 2. API keys

Copy the example env file and fill in whichever providers you want:

```bash
cp .env.example .env
```

You need at least one. All three unlocks tri-review, which is where a lot of the value is.

### 3. Fill in your profile

**The easy way:** open Claude Code in this repo and say **"let's onboard"**. That loads the
`/onboarding` skill, which walks you through API keys and then interviews you to fill in
everything below. It's resumable — you can stop partway and pick up later.

**Or do it by hand:**

In rough priority order:

| File | What goes in it |
|---|---|
| `PROFILE.md` | The canonical profile: conditions, biomarkers, genetics, family history, timeline |
| `profile-digest.md` | The short version that gets inlined into `CLAUDE.md` — keep it tight |
| `current-protocol.md` | What you're taking and doing **right now**, plus always-on safety gates |
| `instructions/IMPORTANT.md` | Your top 2–3 health goals, in priority order |
| `instructions/core_requirements.md` | §2 decision-critical factors, §6 where your raw data lives |
| `agent-state/goals/top-level.yaml` | The same goals in structured form |

Then regenerate the agent prompt:

```bash
uv run python scripts/synthesize_agent.py
```

`CLAUDE.md` is **auto-generated** from `instructions/` + `agent-state/` + the `.meta.yaml`
sidecars. Never edit it directly — edit the sources and re-run the script (a pre-commit
hook also regenerates it).

### 4. Point the GitHub helper at your repo

In `lib/github_links.py`, set `GITHUB_REPO` to your own `owner/repo`.

## Daily use

Just talk to the agent. It reads the relevant running note first, then engages. When you
mention a symptom, lab result, or protocol change, it logs the observation to the right
topic note so the context survives the conversation.

Useful commands:

```bash
# Search everything (LLM-backed, natural language)
uv run python scripts/local_search.py --query "sleep quality interventions"

# Multi-model review of a proposal
uv run python scripts/tri_review.py proposals/<id>-<name>/proposal.md

# Grounded web search (reaches Reddit/forums, useful for real-world side effects)
uv run python scripts/gemini_search.py "What do people report about <drug> long term?"
```

## How it's organized

```
PROFILE.md              canonical profile
profile-digest.md       short version, inlined into CLAUDE.md
current-protocol.md     what you're doing right now + safety gates
experiments/to-try.md   gated backlog -- each item names its trigger

running-notes/<topic>/  current_state.md + user_observations.md per health area
deep-research/          research reports
proposals/              formal proposals with review cycles
brainstorms/            exploratory work

instructions/           source files for CLAUDE.md
agent-state/            goals, insights, questions, decisions, tags
lib/ + scripts/         the machinery
.claude/                agent + skill definitions
```

Every tracked document has a `.meta.yaml` sidecar controlling how it surfaces in search
and how much of it gets inlined into `CLAUDE.md` (`full` / `long` / `short` / `none`).
That's the mechanism that keeps the agent's context useful as the repo grows.

## Configuring models

`api_config.yaml` maps roles (`primary`, `critic`, `critic_gpt`, `critic_claude`,
`aggregator`, `fast`) to models, with reasoning-effort tiers per role. Change models
there, never in code — a pre-commit hook enforces this.

Note `fallback_model` on the Anthropic roles: some models' safety classifiers occasionally
decline biology and medicine prompts, which is most of what this repo does. When that
happens the call transparently retries on the fallback model rather than returning an
empty review. See `lib/anthropic_fallback.py`.

## ⚠️ Privacy

This template is public and contains no health data. **Your copy will not stay that way** —
it is designed to hold a complete medical history. Before you push anything:

- **Make the remote private.** There is no undo on a public push.
- **Never commit `.env`** (already gitignored).
- **Gitignore raw genetic data.** A 30x WGS VCF is 250MB+ and is the most identifying
  file you will ever own. Commit the *analysis*, not the genome.
- Assume anything committed is permanent — git history outlives file deletion.

## ⚠️ Not medical advice

This system supports decisions; it does not make them. It has no clinician in the loop, it
can be confidently wrong, and it does not know what it hasn't been told. Take its output
to an actual doctor before acting on anything that matters — especially prescriptions,
dose changes, and anything involving a drug interaction.
