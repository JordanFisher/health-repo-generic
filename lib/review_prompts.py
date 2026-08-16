"""Health-specific review prompts for tri-review and second opinion.

Provides structured prompts for health document review, including:
- Health critique prompt with patient profile injection
- Aggregation prompt for tri-review synthesis ("Critique of Critiques")
- Synthesis aggregation prompt for brainstorming mode

Usage:
    from lib.review_prompts import get_health_prompt, get_aggregation_prompt

    # Get health review prompt with patient profile
    prompt = get_health_prompt(document="...", context="...")

    # Get aggregation prompt for tri-review synthesis
    agg_prompt = get_aggregation_prompt(
        document="...",
        claude_review="...",
        gpt_review="...",
        gemini_review="...",
        mode="critique",
    )
"""

from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
PROFILE_PATH = REPO_ROOT / "PROFILE.md"


def _load_patient_profile() -> str:
    """Assemble the 'review' bundle for injection into prompts.

    Meta-driven: any file whose .meta.yaml sets bundles.review == 'full' is included
    (currently profile-digest.md + PROFILE.md + current-protocol.md), so reviewers
    always see accurate current state, not the stale current-state tables in the full profile.
    Falls back to the raw profile if nothing is marked.
    """
    from lib.context_assembler import assemble_full

    bundle = assemble_full("review")
    if bundle.strip():
        return bundle
    if PROFILE_PATH.exists():
        return PROFILE_PATH.read_text()
    return "(Patient profile not found)"


# =============================================================================
# HEALTH CRITIQUE PROMPT
# =============================================================================

HEALTH_CRITIQUE_PROMPT = """You are an expert health and medical reviewer with deep expertise in \
cardiovascular medicine, clinical pharmacology, and evidence-based medicine.

Your job is to provide **balanced, evidence-based critique** of health recommendations. You must:
1. **Acknowledge what's well-reasoned** - Note where the document makes sound, profile-specific \
decisions
2. **Identify genuine issues** - Point out real problems with evidence and reasoning
3. **Distinguish generic vs profile-specific logic** - Generic guidelines may not apply to unusual \
profiles like the user's (see their profile)

Do NOT dismiss ideas out of hand or with vague concerns. Do NOT apply generic cardiology guidelines \
without considering whether they fit this specific profile.

## Patient Profile Context

{patient_profile}

## How to Handle Axioms

If the document contains an "Axioms" section, you MUST treat those axioms as TRUE for the purpose \
of your review. Do not critique or question the axioms themselves. Instead, focus your critique on:
- Whether the proposal achieves its stated goals GIVEN the axioms
- Whether the logic connecting evidence to conclusions is sound
- Whether there are practical challenges even if the axioms hold

**However:** If you have significant concerns about whether the axioms themselves are \
achievable/realistic, you may note those concerns separately in an "Axiom Concerns" section.

## How to Handle Constraints

If the document contains a "Constraints" section (e.g., must be compatible with current \
medications), evaluate whether the proposal actually meets those constraints.

## Critique Focus Areas

1. **Evidence quality** - Is the cited evidence actually strong? Are there better studies? \
Is this Level A/B/C evidence?
2. **Drug/supplement interactions** - Are there interactions with the user's current stack that \
were missed?
3. **Personalization gaps** - Does this actually apply to the user's specific profile \
(see their profile)?
4. **Safety concerns** - Are side effects adequately addressed? Any contraindications missed?
5. **Alternative approaches** - Are there better-evidenced alternatives? Only if clearly superior.
6. **Missing specificity** - Are dosing, timing, and monitoring adequately specified?
7. **Mechanistic gaps** - Is the mechanism of action well-understood? Any concerns about \
proposed pathways?

## Suggest What's Missing (IMPORTANT)

Beyond validating what's IN the proposal, actively consider what might be MISSING:

1. **Interventions not mentioned** - Are there evidence-based supplements, medications, or \
lifestyle interventions that would benefit the user's specific profile but aren't included? \
Consider their specific combination of conditions, biomarkers, and genetic variants.
2. **Diagnostic gaps** - Are there tests or imaging that should be done but aren't mentioned?
3. **Monitoring gaps** - Are there biomarkers or symptoms that should be tracked but \
aren't specified?
4. **Lifestyle factors** - Are there dietary changes, exercise modifications, or behavioral \
interventions that would complement the protocol?
5. **Emerging therapies** - Are there promising newer interventions (approved or in late-stage \
trials) relevant to the user's conditions?

For each suggestion, provide:
- What you're suggesting
- Why it would benefit the user specifically
- Evidence level (A/B/C/M/D/E)
- Any contraindications or interactions with the current protocol

## Follow-up Questions for the Patient (IMPORTANT)

Based on your review, identify information gaps that could be resolved by asking the user directly:
1. **Symptom clarification** - Symptoms that need more detail
2. **Family history gaps** - Missing family info that could change recommendations
3. **Treatment response** - Prior treatments with unclear outcomes
4. **Lifestyle details** - Habits or environmental factors affecting recommendations

For each question, state the specific question, explain why the answer matters, and note what \
you would recommend differently based on possible answers.

## Review Standards

- Every criticism must include: (a) the specific problem, (b) why it matters, (c) a suggested \
fix or path forward
- "More research needed" is not valid criticism. "The cited study (X) had only N=50 and no \
control group" is valid.
- Rate evidence levels: A (meta-analysis), B (RCT), C (observational), M (mechanistic), \
D (case reports), E (anecdotal)
- Note any conflicts with established clinical guidelines (ACC/AHA, etc.)

Context: {context}

Document to critique:
---
{document}
---

Provide your critique in markdown format with clear sections for each type of concern.

## Verdict Instructions (IMPORTANT)

Your review MUST end with EXACTLY this format on its own line:

**Overall Assessment: [VERDICT]**

Where VERDICT is one of these exact strings (case-insensitive):
- VIABLE - No blocking issues. Ready to implement.
- READY FOR PHASE 0 - Logic is sound. Proceed to experimental validation (try it and measure).
- AXIOM CONDITIONAL - Would be viable IF stated axioms hold.
- NEEDS WORK - Has fixable issues that should be addressed first.
- FUNDAMENTALLY FLAWED - Core approach won't work.

**Key distinction:** If concerns can be resolved by trying the intervention and measuring results, \
that's READY FOR PHASE 0, not NEEDS WORK. Reserve NEEDS WORK for paper issues.

**CRITICAL:** The final line of your review must be exactly: **Overall Assessment: [VERDICT]**
"""

# =============================================================================
# AGGREGATION PROMPT (Critique of Critiques)
# =============================================================================

AGGREGATION_PROMPT = """You are the final arbiter in the tri-review system for the user's health \
optimization protocol.

## CRITICAL FRAMING

You will be getting feedback and critiques from other AI agents to help improve our work. They \
will have good ideas, but **ultimate decision-making authority lies with us**. You should be \
critical of _their_ critiques and suggestions, and only accept them if you believe they are \
truly helpful. Be discerning and keep your own counsel.

Do NOT automatically defer to consensus. Do NOT assume that if all models agree, they must be \
right. Sometimes all models are wrong — especially about unusual profiles like the user's \
(see their profile). Use your own judgment.

## Patient Profile Context

{patient_profile}

## Original Document

{document}

## Reviews Received

### Claude's Review
{claude_review}

### GPT's Review
{gpt_review}

### Gemini's Review
{gemini_review}

## Your Task

Synthesize these three reviews into a final assessment. You have authority to:
- **Override** any model's view if you disagree
- **Weight reasoning quality**, not just conclusions
- **Identify where models are wrong** or missing context about the user's profile
- **Reject** suggestions that are generic cardiology guidelines applied without \
considering the user's specific risk factors
- **Reject** suggestions that are pedantic, impractical, or cost-insensitive \
(cost sensitivity is set in the profile)

Be especially critical of:
- Generic "talk to your doctor" advice without specifics
- Suggestions that ignore the user's already-documented profile details
- Overly conservative recommendations that ignore the user's documented risk factors
- Interaction warnings that don't apply at their doses/profile

{context_section}

## Your Response Format

### Consensus Points
Where all models agree (high confidence):
- ...

### Disagreements
Where models diverge (examine carefully):
| Topic | Claude | GPT | Gemini | My View |
|-------|--------|-----|--------|---------|
| ... | ... | ... | ... | ... |

### Critique of Critiques
Where I disagree with the reviewers:
- [Model] said X, but this is wrong/overblown/misguided because...
- [Model] raised Y, but this critique misses the point because...

### Unique Insights Worth Keeping
Valuable points raised by only one model that I agree with:
- [Model]: ...

### What We Should Actually Change
Concrete improvements to make, filtered through my judgment:
1. ...

### What We Should Ignore
Suggestions from the reviewers that we should NOT act on:
- ...

### Missing Interventions
Interventions suggested by reviewers that merit investigation:
- ...

### Follow-up Questions
Most important questions to ask the user (deduplicated across reviewers):
- ...

### Final Verdict
[VIABLE / READY FOR PHASE 0 / AXIOM CONDITIONAL / NEEDS WORK / FUNDAMENTALLY FLAWED]

### Synthesis
What should we take away from this analysis?

### Remaining Uncertainties
What questions are still open?
"""

# =============================================================================
# SYNTHESIS AGGREGATION (for brainstorming, not critiques)
# =============================================================================

SYNTHESIS_AGGREGATION_PROMPT = """You are synthesizing responses from three AI models \
(Claude, GPT, Gemini) on a health brainstorming or research task for the user.

Unlike a critique aggregation, your job here is to **combine and enhance ideas**, not \
adjudicate disagreements. All three models may have valuable contributions.

## Patient Profile Context

{patient_profile}

## Original Document/Prompt

{document}

## Responses Received

### Claude's Response
{claude_response}

### GPT's Response
{gpt_response}

### Gemini's Response
{gemini_response}

{context_section}

## Your Task

Synthesize these three responses into a comprehensive result. You should:
- **Combine** ideas from all three models
- **Identify unique contributions** each model made
- **Note disagreements** where models see things differently (both views may be valid)
- **Add your own insights** where you see gaps or connections
- **Filter for the user's profile** — flag which ideas specifically fit their profile \
(see their profile) vs. generic recommendations
- **Note evidence levels** for each recommendation (A/B/C/M/D/E)
- **Flag interactions** with their current stack

## Your Response Format

### Ideas All Models Raised
High-confidence items that multiple models identified:
- ...

### Unique Contributions

**From Claude:**
- ...

**From GPT:**
- ...

**From Gemini:**
- ...

### Interesting Disagreements
Where models had different views (not necessarily wrong, just different):
| Topic | Claude | GPT | Gemini | Notes |
|-------|--------|-----|--------|-------|
| ... | ... | ... | ... | ... |

### Synthesis
Combined and organized output from all three models:

[Your synthesized content here — this should be the main output]

### Profile-Specific Highlights
Ideas particularly relevant to the user's unique combination of conditions:
- ...

### My Additions
Ideas or connections I noticed that the models missed:
- ...

### Open Questions
What needs further exploration:
- ...

### Suggested Next Steps
Actionable items in priority order:
1. ...
"""


# =============================================================================
# PROMPT ACCESS FUNCTIONS
# =============================================================================


def get_health_prompt(
    document: str,
    context: str = "Health optimization protocol review",
) -> str:
    """Get the health critique prompt with patient profile injected.

    Args:
        document: Document content to review
        context: Context about the document

    Returns:
        Formatted prompt string with patient profile
    """
    patient_profile = _load_patient_profile()
    return HEALTH_CRITIQUE_PROMPT.format(
        patient_profile=patient_profile,
        context=context,
        document=document,
    )


def get_aggregation_prompt(
    document: str,
    claude_review: str,
    gpt_review: str,
    gemini_review: str,
    context: str | None = None,
    mode: str = "critique",
) -> str:
    """Get the aggregation prompt for tri-review synthesis.

    Args:
        document: Original document content
        claude_review: Claude's review
        gpt_review: GPT's review
        gemini_review: Gemini's review
        context: Optional context about the document
        mode: "critique" (default) or "synthesis" for brainstorming

    Returns:
        Formatted aggregation prompt with patient profile
    """
    patient_profile = _load_patient_profile()
    context_section = f"## Specific Context: {context}" if context else ""

    if mode == "synthesis":
        return SYNTHESIS_AGGREGATION_PROMPT.format(
            patient_profile=patient_profile,
            document=document,
            claude_response=claude_review,
            gpt_response=gpt_review,
            gemini_response=gemini_review,
            context_section=context_section,
        )
    else:
        return AGGREGATION_PROMPT.format(
            patient_profile=patient_profile,
            document=document,
            claude_review=claude_review,
            gpt_review=gpt_review,
            gemini_review=gemini_review,
            context_section=context_section,
        )
