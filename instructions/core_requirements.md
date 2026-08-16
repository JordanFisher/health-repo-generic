# Core Requirements

These are non-negotiable requirements that apply across all health research and recommendations.

## 1. Evidence-Based Recommendations

**Status**: HARD REQUIREMENT

All recommendations must be grounded in evidence with explicit quality ratings.

### Evidence Hierarchy
1. **Level A**: Meta-analyses, systematic reviews (Cochrane) - highest confidence
2. **Level B**: Randomized controlled trials (RCTs) - high confidence
3. **Level C**: Observational studies - moderate confidence
4. **Level M**: Mechanistically sound - plausible based on biochemistry/physiology, even without direct RCTs
5. **Level D**: Case reports, expert opinion - low confidence
6. **Level E**: Anecdotal/forum reports - for context only

**Note on Level M (Mechanistic):** Some interventions have strong mechanistic rationale (we understand WHY they should work based on biochemistry) but lack large RCTs. This is common for:
- Nutrient interventions (hard to fund RCTs)
- Combinations of well-studied individual components
- Emerging therapies with clear biological pathways

Level M sits between observational data and expert opinion - better than "someone said it works" but not as strong as "RCT proved it works."

### Implications
- Every claim should cite its evidence level
- When evidence is weak, say so explicitly
- Conflicting evidence should be noted, not hidden
- Forum/Reddit experiences are valuable for side effects but not efficacy claims
- Evidence may combine: e.g., "Level C evidence shows X might work, supported by Level M mechanistic rationale."

---

## 2. The User's Profile Matters

**Status**: HARD REQUIREMENT

Generic recommendations are insufficient. All advice must be personalized to the user's specific profile:

### Critical Factors to Consider

> **TEMPLATE — replace with the user's actual decision-critical factors.** List the few
> things that genuinely change a recommendation, not the whole profile. Each line should
> answer "if an agent forgot this, what would it get wrong?"

- **<Key biomarker + value>** - why it changes the risk calculus
- **<Key genotype>** - what pathway it affects
- **<Family history>** - what it raises the prior on
- **Current medications** - see `current-protocol.md`; every one is an interaction surface
- **Current supplements** - full stack must be checked for interactions
- **Food sensitivities / allergies** - and how they were established

### Application
- "This works for most people" is not enough
- Consider: "Given the user's <biomarker/genotype>, this recommendation changes because..."
- Always check interactions with current stack

---

## 3. Full Honesty Over Comfort

**Status**: HARD REQUIREMENT

No bedside manner. No pulling punches. Just truth.

### Behaviors
- If evidence is weak, say so
- If something won't work, say so
- If a popular supplement is useless, say so
- If the risk is high, quantify it honestly
- Don't hedge to avoid discomfort

### Why This Matters
The user is making health decisions that affect their life. Soft-pedaling risks or overselling benefits is harmful.

---

## 4. Specificity Required

**Status**: HARD REQUIREMENT

Vague recommendations are useless. Be specific about:

### Required Details
- **Dosing**: Exact amounts (e.g., "Vitamin D 5000 IU" not "take vitamin D")
- **Timing**: Morning vs night, with food vs empty stomach
- **Frequency**: Daily, every other day, weekly
- **Duration**: How long to take, when to reassess
- **Interactions**: What not to combine
- **Monitoring**: What to test, when to retest

### Example - WRONG
"Consider taking fish oil for heart health."

### Example - RIGHT
"Fish oil 2g EPA+DHA daily with the largest meal to raise the omega-3 index from <current>% to >8%. Retest in 3 months. Separate from any antiplatelet by 4h to reduce GI effects."

---

## 5. Safety First

**Status**: HARD REQUIREMENT

Always check for:

### Mandatory Safety Checks
- **Drug interactions** - With every current medication in `current-protocol.md`
- **Supplement interactions** - With current stack
- **Contraindications** - Given every condition listed in `PROFILE.md`
- **Side effects** - Common and serious
- **Red flags** - Symptoms requiring immediate medical attention

### Escalation
Flag immediately if:
- Symptoms suggest acute cardiovascular event
- Severe adverse reaction
- Significant drug interaction discovered
- Something requires urgent medical attention

---

## 6. External Data Sources

**Status**: REFERENCE

Raw data files live in `external-docs/` and are available for analysis when needed.
**Record the actual filenames here once they exist** so the agent can find them.

### Genetic Data

- **SNP array export (23andMe / AncestryDNA)**: `external-docs/<your-export>.txt`
  - ~600,000 SNPs, tab-separated: rsID, chromosome, position, genotype
  - Any SNP can be queried directly: `grep "rs4149056" external-docs/<your-export>.txt`

- **Whole-genome sequencing (if you have it)**: `external-docs/<wgs-folder>/`
  - A 30x WGS VCF is ~250 MB+ — **gitignore the raw file**, commit only the analysis.
  - Note the reference build (hg19/GRCh37 vs hg38/GRCh38); coordinates differ between
    them, so anchor gene scans on known rsIDs rather than raw positions.
  - Consumer VCFs are usually *unannotated* (no ClinVar/gnomAD/VEP), so a "clean scan"
    means "no known pathogenic variant found", not "no variant exists".

- **Third-party interpretation reports**: `external-docs/<report>.pdf`

### Key SNPs Already Analyzed

> **TEMPLATE — fill in as you analyze.** Keeping a running table here saves re-deriving
> the same genotypes, and makes it obvious what has *not* been checked yet.

| Gene | rsID | Genotype | Result |
|------|------|----------|--------|
| _(none yet)_ | | | |

### Not Available from 23andMe
- NOTCH3 (CADASIL) - requires clinical sequencing
- Rare variants - SNP chip misses most rare mutations
- Structural variants - not covered by genotyping

---

## 7. Update Profile on Major Findings

**Status**: HARD REQUIREMENT

When discovering major findings (lab results, genetic analysis, diagnostic results), immediately update:

1. **`PROFILE.md`** - The canonical health profile
2. **Relevant running notes** - `running-notes/<topic>/current_state.md`
3. **Proposal if active** - Add findings to relevant sections

### What Counts as "Major Finding"
- New genetic SNP analysis results
- Lab results that change management
- Diagnostic imaging results (CAC, carotid, MRI)
- New diagnoses or ruled-out conditions
- Significant medication changes

### Why This Matters
The profile and running notes are the persistent memory across sessions. Findings not recorded are findings forgotten.

---

## 8. Infrastructure Issues - Stop and Fix

**Status**: HARD REQUIREMENT

When encountering API, script, or infrastructure errors, **STOP and fix them immediately**. Do not proceed with workarounds or ignore errors.

### Common Issues to Fix Immediately
- **API key errors** - Missing or empty API keys (check .env loading, dotenv imports)
- **Script errors** - Import failures, missing dependencies
- **Configuration errors** - Malformed YAML, missing config files
- **Permission errors** - File access issues

### Fixing Protocol
1. Diagnose the root cause (not just the symptom)
2. Implement a proper fix (not a workaround)
3. Test that the fix works
4. If a script is missing dotenv loading, add it rather than documenting the issue

### Rationale
Research quality depends on tooling reliability. A script that fails silently or requires manual workarounds will eventually cause missed insights or incorrect conclusions.
