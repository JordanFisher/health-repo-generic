---
name: onboarding
description: First-run setup for a fresh health-repo. Walks the user through API keys, then interviews them to fill in PROFILE.md, profile-digest.md, current-protocol.md, goals, and their first running notes. Use when the user says "let's onboard", "set this up", "I just cloned this", or when PROFILE.md is still the untouched template.
---

# Onboarding Skill

Turn an empty template into *this user's* health repo.

You are interviewing a real person about their body. Two things follow from that:

1. **Go at their pace, in their order.** This is a conversation, not a form. If they answer
   three questions in one sentence, take all three and move on. If they don't know
   something, write "unknown" and continue — an honest gap is more useful than a guess.
2. **Never invent clinical detail.** If they say "I think my cholesterol was around 200",
   record exactly that, with the hedge intact. Fabricated precision in this repo becomes
   fabricated precision in every downstream recommendation.

Sessions can end mid-way. Always be resumable: write each section to disk as you complete
it rather than holding everything to the end.

---

## Phase 0 — Orient

Check what's already done, so a resumed session doesn't re-ask everything:

```bash
grep -c "YYYY-MM-DD" PROFILE.md current-protocol.md profile-digest.md 2>/dev/null
ls .env 2>/dev/null && echo "env exists" || echo "no .env yet"
```

Tell the user what you found and what's left. Then ask which they want to do first:
**API keys** (5 min, unblocks the tooling) or **the health interview** (30–60 min, the
substance). Either order works.

---

## Phase 1 — API keys

The repo needs at least one provider. All three unlock tri-review (Claude + GPT + Gemini
reviewing the same proposal independently), which is where much of the value is.

```bash
cp .env.example .env    # if it doesn't exist yet
```

Then tell them where to get each key:

| Provider | Where | Env var |
|---|---|---|
| Anthropic (Claude) | console.anthropic.com → API Keys | `ANTHROPIC_API_KEY` |
| OpenAI (GPT) | platform.openai.com → API keys | `OPENAI_API_KEY` |
| Google (Gemini) | aistudio.google.com → Get API key | `GEMINI_API_KEY` |

**Have the user paste keys into `.env` themselves.** Do not ask them to send keys to you
in chat — chat history is a worse place for a credential than a gitignored file. Say this
out loud; it's a reasonable thing for them to wonder about.

Then verify each configured provider actually works, and report plainly which succeeded:

```bash
uv run python -c "
from lib.api_config import get_model_config, get_api_key
for role in ['primary','critic','critic_gpt']:
    c = get_model_config(role)
    k = get_api_key(c.provider)
    print(f'{c.provider.value:10s} {c.model:26s} key={\"set\" if k else \"MISSING\"}')
"
```

If a key is missing, note which features degrade (no GPT key → tri-review falls back to
two models) and move on. Don't block onboarding on it.

**Also flag now, while you're in setup:** `lib/github_links.py` has `GITHUB_REPO` set to a
placeholder. If they plan to use a remote, it needs their `owner/repo`.

---

## Phase 2 — The health interview

Work through these in order, writing to disk as you go. Reflect answers back in your own
words before writing — misheard detail is the main failure mode here.

### 2a. Basics → `PROFILE.md`
Age, sex, height, weight, resting HR, typical BP. Anything they track already (a wearable,
a scale, a BP cuff) — knowing what data already exists shapes everything later.

### 2b. Why they're here → `instructions/IMPORTANT.md` + `agent-state/goals/top-level.yaml`
**This is the most important question in the whole interview.** Ask it directly:

> "What are the two or three things about your health you most want to change or
> understand? In your own words."

Push gently for specificity — "more energy" is a start, "I crash at 3pm every day and it's
affecting my work" is actionable. Record their words, dated. Then write the same goals in
structured form to `agent-state/goals/top-level.yaml` with priorities.

Keep it to 2–4 goals. A list of ten isn't a priority list, and the ordering is what the
agent uses to break ties when recommendations conflict.

### 2c. Conditions → `PROFILE.md`
Diagnosed conditions, and for each: who diagnosed it, when, how well controlled. Also ask
what they suspect but haven't had confirmed — that belongs in the repo too, clearly marked
as unconfirmed.

### 2d. Medications & supplements → `current-protocol.md`
Everything currently taken: name, dose, timing, and what it's for. Then the more valuable
question:

> "What have you tried and stopped? And why did you stop?"

Stopped-and-why prevents the agent from re-suggesting something that already failed.

### 2e. Family history → `PROFILE.md`
Condition, which relative, **age at onset**. Onset age is what makes family history
actionable — a parent with heart disease at 45 means something very different from at 85.
Cover: cardiovascular, cancer, diabetes, autoimmune, neurological, psychiatric.

Be matter-of-fact here. Some of this will involve people they've lost.

### 2f. Allergies, sensitivities, triggers → `PROFILE.md` + `current-protocol.md`
For each: the reaction, and **how it was established** — formal testing, a deliberate
elimination-and-rechallenge, or a strong observed pattern. That distinction determines how
much weight to give it.

Anything with a serious reaction goes into **Active Safety Gates** in
`current-protocol.md`, not just the profile.

### 2g. Labs & biomarkers → `PROFILE.md`
Do they have recent bloodwork? If they have a PDF or portal export, offer to read it. Get
the trend where possible, not just the latest value — direction is usually more decision-
relevant than a single number.

If they use Function Health, point them at the `/function-health` skill.

### 2h. Genetics → `PROFILE.md`
Have they done 23andMe, AncestryDNA, or WGS? If so, where is the file?

**Say this explicitly:** raw genetic data should go in `external-docs/` and is
**gitignored by default** — it's large and it's the most identifying file they will ever
own. Commit the analysis, never the genome.

### 2i. Lifestyle → `PROFILE.md`
Diet pattern, exercise, sleep, alcohol/caffeine/nicotine, stress and work pattern.

### 2j. Timeline → `PROFILE.md`
Major health events in date order. This is what lets the agent later notice "X started
right after Y" — invisible in a snapshot, obvious in a timeline.

---

## Phase 3 — Derive the digest

Write `profile-digest.md` yourself from what you've gathered. Don't interview for this.

Inclusion test: **would an agent get something wrong if it didn't know this?** If not, it
belongs in `PROFILE.md`, not the digest. The digest is inlined into `CLAUDE.md` on every
session, so length here is a real cost.

Then populate **Active Safety Gates** in `current-protocol.md` — the standing rules that
should override any recommendation (interactions, contraindications, hard limits). An
agent should be able to read that list alone and refuse a bad suggestion.

---

## Phase 4 — Seed running notes

Create a running note per active health area, one per goal plus any major condition:

```bash
uv run python scripts/create_running_note.py --topic "<topic>" --title "<Title>"   # if present
```

If no helper script exists, create `running-notes/<id>-<topic>/` by hand with
`current_state.md` (+ `.meta.yaml`) and `user_observations.md`. Follow the structure of
any existing note.

---

## Phase 5 — Build and verify

```bash
uv run python scripts/update_meta.py PROFILE.md          # one file at a time
uv run python scripts/update_meta.py current-protocol.md
uv run python scripts/update_meta.py profile-digest.md
uv run python scripts/synthesize_agent.py                # regenerate CLAUDE.md
```

Then check the result is actually coherent — read the generated `CLAUDE.md` and confirm it
describes *this* person. Report to the user:

- What's filled in, and what's still marked unknown
- Which providers are live
- The top 3 gaps worth closing next (usually: recent labs, family history detail, a
  medication they couldn't remember the dose of)

---

## Privacy — say this before they push anything

Don't bury it:

- **Make the remote private before the first push.** There is no undo on a public push of
  a medical history.
- `.env` and raw genetic data are gitignored — keep it that way.
- Git history outlives file deletion. Anything committed should be assumed permanent.

---

## And the honest caveat

Tell them once, plainly, at the end: this system supports decisions, it doesn't make them.
It has no clinician in the loop, it can be confidently wrong, and it only knows what it's
been told. Anything that matters — prescriptions, dose changes, drug interactions — goes
to an actual doctor first.

Say it once and don't repeat it every session. Constant hedging makes the useful warnings
invisible.
