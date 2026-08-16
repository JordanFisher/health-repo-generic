# Health Profile

> **This is the canonical profile.** Everything else in the repo personalizes off this
> file, so its accuracy is the single biggest determinant of how useful the whole system
> is. Fill it in as you go — an empty section is fine, a *wrong* section is not.
>
> Quick-reference version → [`profile-digest.md`](profile-digest.md) (keep them in sync).
> What you're currently taking/doing → [`current-protocol.md`](current-protocol.md).

**Last updated:** YYYY-MM-DD

---

## Basics

| | |
|---|---|
| **Age / sex** | |
| **Height / weight** | |
| **Resting HR / BP** | |
| **VO₂max (if known)** | |

---

## Active Conditions

One line each: the condition, how it was established (self-observed / clinician dx /
lab-confirmed), and how well controlled it currently is.

| Condition | Established by | Status |
|---|---|---|
| | | |

---

## Biomarkers

Track the *trend*, not just the latest value — a number in isolation rarely changes a
decision, but a direction does. Add a column per draw.

| Marker | Ref range | YYYY-MM-DD | YYYY-MM-DD | Notes |
|---|---|---|---|---|
| | | | | |

**Imaging / diagnostics:** (CAC, carotid ultrasound, MRI, DEXA, sleep study, …)

---

## Genetics

> **Caveat worth keeping:** consumer SNP arrays cover ~600K of ~3B positions and miss most
> rare variants. Whole-genome data is usually *unannotated* — "no pathogenic variant
> found" means exactly that, not "no variant exists." Record which platform each result
> came from, because it bounds what the result can mean.

| Gene | rsID | Genotype | Interpretation | Source |
|---|---|---|---|---|
| | | | | |

**Pharmacogenomics** — flag anything a prescriber needs to know (CYP2D6, CYP2C19,
SLCO1B1, VKORC1, …):

| Gene | Phenotype | Clinical implication |
|---|---|---|
| | | |

---

## Family History

Condition, which relative, and age at onset — onset age is what makes it actionable.

| Condition | Relative | Age at onset |
|---|---|---|
| | | |

---

## Medications & Supplements

Current detail lives in [`current-protocol.md`](current-protocol.md). Record **history**
here — things tried and stopped, and *why* they were stopped, which is usually the more
valuable half.

| Intervention | Dates | Outcome / why stopped |
|---|---|---|
| | | |

---

## Allergies, Sensitivities & Triggers

Include how each was established (challenge, elimination, testing, or just a strong
observed pattern) — it determines how much weight to give it.

| Trigger | Reaction | How established |
|---|---|---|
| | | |

---

## Lifestyle

- **Diet:**
- **Exercise:**
- **Sleep:**
- **Alcohol / caffeine / nicotine:**
- **Stress / work pattern:**

---

## Timeline

Major health events in date order. This is what lets an agent spot "X started right after
Y" patterns that are invisible in a snapshot.

| Date | Event |
|---|---|
| | |
