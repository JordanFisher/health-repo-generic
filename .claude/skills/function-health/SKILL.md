---
name: function-health
description: Pull the user's Function Health lab results programmatically, extract full biomarker trends, and log them into the running notes. Use whenever new labs are drawn/expected, or when you need historical biomarker values (lipids, ferritin, thyroid, etc.) instead of hand-transcribing PDFs.
---

# Function Health Skill

Pull the user's labs from Function Health and get them into the repo, with full history.

This repo ships the Python extractor **`scripts/function_health_export.py`**, which turns a
synced Function Health data dump into clean biomarker trends.

**You must supply the sync tool yourself.** Function Health publishes no official API. The
community project **[function-health-exporter](https://github.com/bogini/function-health-exporter)**
(MIT) reverse-engineers one; clone it into `tools/` and build it. Understand that it depends on
undocumented endpoints, so it breaks when Function Health changes their frontend — and satisfy
yourself that using it is consistent with their terms before you do.

If you don't use Function Health, ignore this skill entirely and enter labs into `PROFILE.md`
by hand.

## When to use

- the user mentions a new blood draw, or results are expected to be dripping in.
- You need a biomarker's history/trend (e.g. "what's the ferritin trend?", "did LDL move?").
- Time to reconcile the repo's lab notes with what Function actually has.

## Workflow

### 1. Sync (the user runs — needs their password)
Auth is interactive and the password must not pass through the agent. Ask the user to run:
```
! node tools/<your-fh-cli>/dist/cli.js sync
```
(First-time only: `npm install && npm run build` inside the CLI directory, then
`… cli.js login` once. Tokens cache at `~/.function-health/`, so later `sync`s are non-interactive.)

### 2. Extract (agent runs)
```bash
uv run python scripts/function_health_export.py --latest                       # newest draw + prior value
uv run python scripts/function_health_export.py --trends                        # full trend table, all markers
uv run python scripts/function_health_export.py --trends --markers "ldl,ferritin,tsh"
uv run python scripts/function_health_export.py --json                          # structured, for scripting
```

### 3. Log into the running notes (follow the repo's dual-logging rule)
New labs go in **two** places (see root `CLAUDE.md` → "Lab Results - Special Handling"):
1. **Master:** `running-notes/2512-00007-lab_results/` — `current_state.md` (dated table) +
   `user_observations.md`. Note draw date, what the user was taking, and mark the round **PARTIAL** if
   still dripping.
2. **Topic notes:** duplicate relevant markers to the affected note(s) — cardiovascular, methylation,
   `mood_motivation_energy` (iron/energy), hormones, etc. Use `lib/observations.py` helpers or append
   in each note's existing format.

Always record prior value + delta and what it means for the user's stated priorities
(see `instructions/IMPORTANT.md`).

## Gotchas (the important ones)

- **Drip:** a single draw's markers release over ~a week, so the latest round is usually **partial**.
  Re-sync + re-extract across the week; don't call a marker "missing" until the draw fully lands.
- **⚠️ DON'T trust the CLI/extractor for "is the round complete."** `cli.js check`/`status` "0 pending
  requisitions" and the extractor's `round-meta.json` are **unreliable** — `round-meta.json` can mis-point
  at an *older* requisition, and a requisition reads APPROVED while still dripping. **Authoritative check:**
  open `~/.function-health/exports/<date>/requisitions.json`, take the newest requisition, read
  **`allResultsAvailable`** (false ⇒ more coming), then diff `visits[].packages` (what was *ordered*)
  against `visits[].biomarkerResults` (what *resulted* — values live in the `testResult` field). An ordered
  add-on package with no matching resulted biomarker = still pending. *(Caught 2026-06-22: a draw called
  "complete" actually still owed zinc, LDL-P/lipoprotein-fractionation, selenium/manganese/iodine/magnesium,
  and mercury.)* Distinguish **pending** (ordered, not resulted — will drip) from **not-ordered** (absent
  from `packages` — needs a new requisition; e.g. ceruloplasmin).
- **Lossy CLI export:** `cli.js export`/`results`/`summary` keep only the latest value per marker.
  Always get history via `scripts/function_health_export.py` (it reads `report.json` directly).
- **Out-of-range flags are vs Function's *optimal* band**, not the clinical reference range — a `*`
  is not necessarily abnormal -- a value can flag as non-optimal while sitting inside the
  clinical reference range. Read the actual reference range.
- **SSO:** login is Firebase email/password; won't work if the account is Google/Apple SSO-only.

## Troubleshooting

- **`login`/`sync` returns 404, or "API request failed":** Function moved their backend host again.
  This is the #1 expected failure. Fix steps (re-discover `BASE_URL` from the live web-app bundle) are
  usually a changed `BASE_URL` — re-discover it from the live web-app bundle.
- **Empty/missing trends:** Function may have changed the report schema; see the same playbook
  (fix `parse_history()` in the extractor and/or `extractResultsFromReport` in `src/client.ts`).

## Files

- `tools/<your-fh-cli>/` — the sync tool you supply (auth/fetch/store). Not shipped with this template.
- `scripts/function_health_export.py` — trend extractor (the thing you actually run).
- `~/.function-health/exports/<date>/report.json` — raw data the extractor reads (outside the repo;
  never commit it — contains full lab history).
