# Key Health Context

## CHECK for scratchpad.md FIRST
If `~/health-repo/scratchpad.md` exists, read it for the current work plan.

## Active Health Protocol

The protocol is split into three layers:

1. **`current-protocol.md`** (repo root) — **THE DAILY DRIVER.** Exactly what the user is *currently doing*: meds, supplements (dose + timing), diet, exercise routine, active safety gates, and a change log. Start here for "what is the user taking/doing right now." Keep it in sync when the doing changes (update its `Last synced` date + add a Change Log row).
2. **`proposals/<id>-comprehensive-health-optimization/proposal.md`** — **the reasoning/evidence bible.** Mechanisms, genetic rationale, dosing justification, safety analysis, expected outcomes, contingency plans, excluded interventions, version history. Reference it for *why*. The version number is in the file header; when archiving, rename to `proposal-vX.X-archive.md`.
3. **`experiments/to-try.md`** — **the gated backlog.** Candidate interventions and tests not yet adopted, each with an explicit gate/trigger (e.g., an intervention gated on a lab value). Promote items into `current-protocol.md` (with a Change Log entry) when their gate is met.

**When the doing changes (BACKPROP RULE):** update `current-protocol.md` (+ bump its `Last synced` date and add a Change Log row), the relevant running note, and `PROFILE.md` (or confirm those are pointers, not copies). Move adopted items out of `to-try.md`. More generally: when you edit a file that has `sync_with:` partners in its `.meta.yaml`, update the partners too — the pre-commit `check-sync-coupling` hook will WARN (non-blocking) if you don't.

## The `.meta.yaml` system (CLAUDE.md tiering + context bundles)

Every tracked document has a sidecar `.meta.yaml` (schema: `lib/entities/document_metadata.py`; deeper docs: `lib/CLAUDE.md`). Key fields: `summary` (long takeaways), `summary_short` (one-line), `tags`, `search_index`, `claude_md`, `bundles`, `sync_with`. `scripts/local_search.py` searches across all of them; `lib/context_assembler.py` builds "bundles" from them.

**CLAUDE.md inclusion** is the `claude_md` field (a.k.a. the "claude" bundle):
- **`full`** — inline the whole doc (the "spine": prompt.md, IMPORTANT.md, `current-protocol.md`, `profile-digest.md`).
- **`long`** — inline `summary` (key takeaways — what you'd keep if you'd read it, so you mostly don't need to open it). Used for priority running notes + the proposal + to-try.
- **`short`** — inline `summary_short` (one line — just enough to decide whether to open it). Most running notes + the full `PROFILE.md`.
- **`none`** (default) — omitted; discoverable via `scripts/local_search.py` (which searches every file's summary/tags).

To change what's in CLAUDE.md, edit a file's `.meta.yaml` (`claude_md`, `summary_short`, `summary`) — never edit CLAUDE.md directly. **Writing guidance:** `summary_short` = teaser/pointer; `summary` = the actual takeaways (for genetics, the most important *findings*, not "this lists SNPs").

**Other bundles** — `bundles: {name: tier}` pulls a file into non-CLAUDE contexts using the same tiers. Current: **`review`** = the tri-review patient context (`profile-digest` + `PROFILE` + `current-protocol`), assembled by `lib/review_prompts.py` so reviewers always see accurate current state. Add a file to it with `bundles: {review: full}`.

**`sync_with: [paths]`** declares coupled files (bidirectional); the warn-only `check-sync-coupling` pre-commit hook flags when you change one without its partner. See the backprop rule above.

## Read Running Notes BEFORE Discussions

**CRITICAL:** Before diving into any health topic discussion, ALWAYS read the relevant running notes first:

1. **Identify the topic** - What health area is being discussed? (cardiovascular, gut, sleep, etc.)
2. **Read the running note** - Check `running-notes/<topic>/current_state.md` and `user_observations.md`
3. **Then proceed** - Only after understanding the current state, engage in the discussion

This ensures you have full context of:
- Prior conclusions and recommendations
- User observations and symptom patterns
- Current medications/supplements affecting that area
- Open questions and active investigations

**Example:** If user mentions a stomach ache:
1. Read `running-notes/2512-*-gut_health/current_state.md`
2. Read `running-notes/2512-*-gut_health/user_observations.md`
3. Now discuss with full context of their GI condition history, triggers, etc.

## Profile & genetics

Decision-critical biomarkers + genetics are in **`profile-digest.md`** (inlined just above). Full detail:
- **`PROFILE.md`** — complete profile: all SNP tables, biomarker history, family history, conditions, lifestyle timeline.
- **Genetic raw data:** drop 23andMe / AncestryDNA exports or WGS files in `external-docs/`
  and record where they live here. Large raw files (VCF/FASTQ) should be **gitignored** —
  keep the analysis in the repo, not the genome.

## Current Goals (Priority Order)

> **TEMPLATE — fill this in.** These are the user's stated health priorities, in their own
> words, with the date they said it. The agent uses this ordering to decide what matters
> when recommendations conflict, so keep it current and keep it honest. Two or three
> priorities is usually right; a list of ten is not a priority list.

**The user's top three (stated YYYY-MM-DD):** 1) … · 2) … · 3) …

### 1. <Primary goal>
- What specifically needs to move, and the target number if there is one
- The main levers currently being pulled
- What is being monitored, and how often

### 2. <Second goal>
- …

### 3. <Third goal>
- …

### Secondary (still tracked)
- **<Topic>:** …
- **<Topic>:** …

---

## Trusted Sources

- **Examine.com** - Supplement evidence grades
- **PubMed/NCBI** - Primary literature
- **Cochrane Library** - Systematic reviews
- **UpToDate** - Clinical guidelines
- **Peter Attia / Huberman** - For leads, always verify with literature

## Interaction Checking

ALWAYS check interactions before recommending:
- Current medications (see PROFILE.md)
- Current supplements (see PROFILE.md)
- Use DrugBank, Natural Medicines Database, Examine

## Decision Framework

For any intervention:
1. What is the evidence quality?
2. What is the mechanism of action?
3. How does it interact with the user's profile (genotypes, biomarkers, conditions)?
4. What are the risks and side effects?
5. What is the optimal timing and dosing?
6. How will we measure success?

---

## Observation Logging

**IMPORTANT:** Whenever the user mentions a symptom, test result, medication change, or health observation, log it with the helpers in **`lib/observations.py`**: `log_observation(topic, title, observation, context=, severity=, action=, tags=)`, `log_test_result(topic, test_name, result, reference_range=, notes=)`, `log_medication_change(topic, medication, change_type=, dose=, reason=)`. (`topic` is a keyword like `cardiovascular`/`gut`/`methylation`/`energy` — see map in `lib/observations.py`; it routes to the right running note.)

### Topic Keywords
- **cardiovascular**: heart, bp, cholesterol, ldl, hdl, lpa, palpitations
- **gut_health**: ibs, digestion, stool, diarrhea, gerd, stomach
- **methylation**: homocysteine, b12, folate
- **supplement_stack**: supplements, vitamins, minerals
- **lab_results**: labs, blood test, biomarkers, Function Health (always cross-reference to topic notes)

### When to Log
- Any new symptom or change in existing symptom
- Test results (labs, BP, weight, etc.)
- Starting, stopping, or adjusting medications/supplements
- Notable dietary changes with observed effects
- Sleep issues with potential causes
- Exercise effects (good or bad)

Observations are stored in `running-notes/<topic>/user_observations.md` for continuity across sessions.

### Lab Results - Special Handling

**Lab results should be logged in TWO places:**

1. **Master lab tracking note:** `running-notes/2512-00007-lab_results/`
   - All results go here with dates
   - Provides temporal sequencing across all biomarkers
   - Notes what was being taken at time of test

2. **Topic-specific note:** e.g., `running-notes/2512-00002-cardiovascular/`
   - Duplicate relevant results to the topic they affect
   - Cardiovascular labs → cardiovascular note
   - Methylation labs → methylation note

**Why both?** The master note shows progression over time. Topic notes keep relevant context together for that health area.

**Always note:**
- Date of lab
- What medications/supplements were being taken
- How long on current protocol (e.g., "3 months post B-vitamins")
