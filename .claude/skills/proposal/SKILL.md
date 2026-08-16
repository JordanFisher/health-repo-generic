---
name: proposal
description: Write concrete, detailed proposals for achieving goals. Use when ready to formalize an approach after brainstorming.
---

# Proposal Skill

Write concrete, detailed proposals for achieving goals.

## When to Use
- Ready to propose a specific approach
- Have enough context from brainstorming
- Need to commit to details
- Want formal review of an approach

## Process

### 1. Create Proposal
```python
from lib.create import create_proposal

proposal = create_proposal(
    title="Cardiovascular Risk Reduction Protocol",
    description="Comprehensive protocol for reducing <risk> given <key finding>",
    goal_id="2512-00002",
    directory_name="cv-risk-reduction-v1",
    axioms="""
1. **<Biomarker> is genetically determined**: Cannot be significantly reduced by lifestyle alone
2. **PCSK9 inhibitors are safe long-term**: Based on 5+ year follow-up data
""",
    constraints="""
1. **<Biomarker> target**: Must achieve <target> given <risk factor>
2. **Tolerability**: Minimize side effects that affect quality of life
3. **Cost**: Consider insurance coverage and out-of-pocket costs
""",
    parent_proposal_id="2512-pX41J",  # REQUIRED: ID of parent proposal, or None for top-level
    brainstorm_id="bs-2512-xyz",  # Source brainstorm if applicable
    tags=["cardiovascular", "lpa", "pcsk9i"],
)
print(f"Created proposal: {proposal.id}")
print(f"Document: {proposal.document_path}")

# Top-level proposal (no parent):
proposal = create_proposal(
    title="Simple Proposal",
    description="A straightforward proposal with no special assumptions",
    goal_id="2511-00003",
    directory_name="simple-proposal",
    axioms="",  # Explicitly none
    constraints="",  # Explicitly none
    parent_proposal_id=None,  # Explicitly top-level (REQUIRED - must be explicit)
)
```

**Parent Proposal Hierarchy:**
- All sub-proposals MUST specify `parent_proposal_id` (the parent's proposal ID)
- Top-level proposals MUST explicitly pass `parent_proposal_id=None`
- The system auto-updates the parent's `child_proposal_ids` when you create a child
- Pre-commit hooks warn if a child proposal is modified without touching the parent

### 2. Write the Proposal Document
The created document has this structure:
```markdown
---
purpose: ...
related_goals: [...]
status: draft
---

# Title

## Summary
(Brief overview)

## Axioms
(Assumptions that should be taken as given for this proposal. Reviewers should
assume these are true and focus critique on the rest of the proposal. Examples:
"AGI will arrive within 5 years", "Robotics costs will decrease 10x by 2028")

## Constraints
(Hard requirements the proposal must satisfy. These define success criteria.
Examples: "Must reach cost parity with TSMC by 2030", "Must achieve 1000x
throughput vs the current protocol")

## Background
(Context and motivation)

## Proposal
(Detailed proposal content)

## Rationale
(Why this approach)

## Alternatives Considered
(What else was considered and why rejected)

## Risks and Mitigations
(Potential issues and how to address them)

## Open Questions
(Unresolved questions)
```

**Why Axioms and Constraints matter:**
- **Axioms** let you explore "what if X is true?" without relitigating X
- **Constraints** define clear success/failure criteria for the proposal
- Reviewers can focus on "does the proposal achieve the constraints given the axioms?"
- Without these, reviews often devolve into philosophical debates about assumptions

### 3. Follow the Checklist Workflow

Every proposal gets a `CHECKLIST.md` with a 6-phase workflow. **Follow it systematically:**

1. **Phase 1: Context Gathering** - Read the entire parent proposal, search knowledge base, etc. Make sure you have all the context, requirements, and axioms!
2. **Phase 2: Research & Drafting** - Deep research, write initial draft (use `scratchpad.md` for notes)
3. **Phase 3: Review Cycle** - Self-critique, external reviews, iterate until "viable" verdict
4. **Phase 4: Sub-Proposals** - Create child proposals for major components
5. **Phase 5: Human Interaction** - Create `QUESTIONS.md` for open questions, human answers in `HUMAN.md`
6. **Phase 6: Finalization** - Run polish subagent, update parent proposal if exists. After polishing, be sure to review the new content to make sure you agree with it and that it has all your key points.

See `templates/proposal-checklist.md` for the full workflow template.

### 3b. MAKE DECISIONS AUTONOMOUSLY

**CRITICAL PHILOSOPHY:** You are an engineer, not a secretary. Make decisions yourself whenever possible. But you must NEVER violate the core axioms/constraints/requirements. If you feel you need to, you MUST escalate to human.

**When you receive review feedback:**
1. **Resolve issues directly** - Don't create a question, just fix it
2. **Make technical decisions** - If there's a clear best option, choose it
3. **Update the proposal** - Integrate the fix immediately
4. **Run another review** - Validate your fix worked

**Only escalate to human when:**
- Risk tolerance decision (how much cost/schedule/technical risk is acceptable?)
- Strategic priority (which goal matters more when they conflict?)
- Value judgment (what does "good enough" mean here?)
- Very high stakes (>$10M, critical path, safety implications)

**DO NOT escalate:**
- Technical implementation choices (just pick the best one)
- Standard-of-care solutions (is there an established first-line option? Use it.)
- Clear engineering trade-offs (if option A is better on 3 criteria, choose A)
- Budget phasing (pilot budget vs HVM budget is obvious - clarify and move on)

**Example - WRONG approach:**
```markdown
## Q6. Should the evening dose move earlier?
Options: A) with dinner, B) 2h before bed, C) split dose
Recommendation: Option A
**Awaiting human decision...**
```

**Example - RIGHT approach:**
```markdown
## Evening Dosing Timing ✓ RESOLVED

**Decision:** ESC with helium backside cooling (industry standard) + sequential layer testing.

**Rationale:** Taking it with food improves absorption; an earlier dose avoids the sleep-onset effect.
No alternatives are better. Integrated into proposal.
```

**After making a decision:**
1. Mark the question as ✓ RESOLVED in QUESTIONS.md
2. Update proposal.md with the integrated solution
3. Run a review to validate
4. Move on to the next issue

**The goal:** QUESTIONS.md should be nearly empty. Most "questions" are actually decisions you can make yourself.

5. **Proactively clean up staleness:**
   - When cross-cutting decisions are made (e.g., Kr→Ar, Tunnel in Warehouse), immediately update ALL affected QUESTIONS.md files
   - Don't wait for human to ask - mark resolved questions as ✓ RESOLVED without checking in
   - Scan sibling/child proposals for questions that are now answered by parent decisions
   - Keep the knowledge base current - stale questions create confusion

6. **After decisions are made, iterate on proposals:**
   When HUMAN.md is updated with new decisions:
   1. **Update QUESTIONS.md** - Mark resolved questions as ✓ RESOLVED
   2. **Update the proposal** - Integrate the decision into proposal.md
   3. **Run a review** - Validate the updated proposal still works with the new decision
   4. **Update parent proposal** - Propagate key findings/changes to parent
   5. **Update child proposals** - If decision affects children, update their QUESTIONS.md too

   This ensures decisions flow through the entire proposal tree, not just get recorded.

**Key files in proposal directory:**
- `proposal.md` - The main proposal document
- `CHECKLIST.md` - Tracks workflow progress (check off items as you go)
- `scratchpad.md` - Working notes, brainstorm outputs, review summaries
- `QUESTIONS.md` - Open questions for human review (created in Phase 5)
- `HUMAN.md` - Human answers to questions (human fills in)
- `reviews/` - All review files

### 3c. PORTFOLIO APPROACH FOR UNSOLVED PROBLEMS

**When a problem has no clear single solution, develop a portfolio of approaches.**

This is critical when:
- Review identifies a "showstopper" with no obvious fix
- Industry hasn't solved the problem yet
- Multiple viable approaches exist with different risk profiles
- Early validation is needed before committing to one path

**Structure your portfolio:**

```markdown
## Problem X: [Description]

### Portfolio of Approaches

| Approach | Risk | TRL | Validation Time | Key Question |
|----------|------|-----|-----------------|--------------|
| A: [Name] | LOW | 6 | 2 months | Does it scale? |
| B: [Name] | MED | 4 | 3 months | Cost competitive? |
| C: [Name] | HIGH | 2 | 6 months | Does physics work? |

### Approach A: [Name] (Primary)
**How it works:** ...
**Industry precedent:** ...
**Key validation experiments:** ...
**Risk level:** LOW - [why]

### Approach B: [Name] (Backup)
**How it works:** ...
[etc.]

### Phase 0 Validation Plan
1. Week 1-4: Parallel experiments for A and B
2. Week 5-8: Down-select based on results
3. Week 9-12: Deep dive on winning approach
```

**Key principles:**
1. **Rank by risk** - Put lowest-risk, highest-TRL approaches first
2. **Include validation experiments** - What's the earliest experiment to prove/disprove each?
3. **Define decision criteria** - When do we pick one? What metrics decide?
4. **Don't over-commit** - "We'll try A first, then B if needed" is often best

**Example - WRONG:**
```markdown
## Cleanliness Problem
We'll use plasma dicing. It eliminates particles.
```

**Example - RIGHT:**
```markdown
## Cleanliness Problem: Portfolio of Approaches

### Primary: Plasma Dicing (LOW risk, TRL 6)
Well established in clinical practice. Addresses the mechanism directly.
**Validation:** Particle count <10/die, confirm with acoustic microscopy.

### Backup A: Stealth Dicing + Megasonic (MED risk, TRL 5)
If plasma throughput is insufficient...
**Validation:** AFM roughness <0.5nm after clean.

### Backup B: Hermetic Carrier (HIGH risk, TRL 3)
If particle control during transport fails...
**Validation:** XPS contamination analysis.

### Decision Gate (Week 8)
Down-select to one approach if plasma achieves <5 particles/die.
Otherwise, run parallel tracks through Phase 0.
```

**After developing portfolio, integrate into proposal:**
1. Document all approaches in the relevant section
2. Mark the primary approach clearly
3. Identify decision gates and experiments
4. Link to deep research supporting each approach

### 3d. WRITE UP ISSUES BEFORE DISCUSSING

**When raising a technical issue, create a discussion document FIRST.**

Don't just mention a concern—research it, write it up, and link to it. This ensures:
- The issue is properly understood before discussion
- Options are laid out for decision-making
- Knowledge is preserved regardless of conversation outcome

**Process:**
1. Create `discussions/YYMM-<topic-slug>.md`
2. Research the issue (deep-research if needed)
3. Document findings, options, recommendation
4. Link to the discussion from proposals/reviews

**Discussion document structure:**
```markdown
# Title

**Status:** [OPEN | RESOLVED | ARCHITECTURE DECISION REQUIRED]
**Related:** [links to proposals/goals]
**Research:** [links to deep-research reports]

## The Concern/Problem
What was raised and why it matters.

## Key Findings
Research results, data, physics explanation.

## Options
| Option | Pros | Cons |
|--------|------|------|

## Recommendation
What we should do and why.

## Decision Required (if applicable)
What needs human input vs. what can be decided autonomously.
```

**Example - WRONG:**
```markdown
"Fish oil might cause bleeding with aspirin."
```

**Example - RIGHT:**
```markdown
"See [anticoagulant stacking analysis](discussions/2512-anticoagulant-interactions.md) -
multiple antiplatelet/antithrombotic agents create additive bleeding risk.
Recommended solution: 4+ hour separation and dose limits."
```

### 3e. DOCUMENT UNRESOLVED RISKS

**After final review, explicitly document risks that remain unresolved.**

Even with portfolio approaches and multiple review cycles, some risks cannot be fully resolved without Phase 0 validation. These MUST be documented clearly so:
- Future readers know what to validate first
- Phase 0 experiments are prioritized correctly
- Investors/stakeholders understand remaining uncertainty

**Structure your unresolved risks:**

```markdown
## Unresolved Risks (Date Review)

> **Status:** These risks were identified in review (ID) and require Phase 0 validation.

### HIGH PRIORITY - Potential Showstoppers

| Risk | Description | Impact | Proposed Mitigation | Status |
|------|-------------|--------|---------------------|--------|
| **Name** | What's the issue | If fails, what happens | How we plan to address | NEEDS X |

### MEDIUM PRIORITY - Engineering Challenges

| Risk | Description | Impact | Proposed Mitigation | Status |
|------|-------------|--------|---------------------|--------|
| **Name** | Details | Impact | Mitigation | Status |

### Portfolio Approaches in Place
- ✓ **Risk X** - Primary + backup approaches documented

### Phase 0 Validation Required
1. **Test name:** What to validate and success criteria
2. **Test name:** ...
```

**Status values:**
- `NEEDS DESIGN` - Requires architecture/design iteration
- `NEEDS VALIDATION` - Requires experimental validation
- `NEEDS RECONCILIATION` - Conflicting data must be resolved
- `NEEDS IMMEDIATE VALIDATION` - Blocking other work
- `PORTFOLIO APPROACH` - Multiple approaches defined, will down-select
- `ARCHITECTURE REVIEW` - May require fundamental change

**Key principles:**
1. **Be honest** - Don't hide risks to make the proposal look better
2. **Prioritize** - HIGH/MEDIUM helps readers focus on what matters
3. **Link to reviews** - Reference the second opinion that identified the risk
4. **Define validation** - What experiment would resolve this risk?
5. **Update as resolved** - Mark risks as ✓ RESOLVED when addressed

### 4. Handle Blocking Problems
If you discover a hard problem during writing, create a sub-brainstorm or child proposal:
```python
from lib.create import create_brainstorm, create_proposal

# Sub-brainstorm for hard problems
sub_bs = create_brainstorm(
    title="Optimal Statin Selection",
    description="Explore statin options given muscle sensitivity concerns",
    goal_id="2512-00002",
    directory_name="statin-selection",
    parent_proposal_id=proposal.id,
)

# Or child proposal for major components
child = create_proposal(
    title="Supplement Timing Protocol",
    description="...",
    goal_id="2512-00002",
    directory_name="supplement-timing-v1",
    parent_proposal_id=proposal.id,
    axioms="",
    constraints="",
)
```

### 5. Submit for Review
```python
from pathlib import Path
from lib.entities.proposal import Proposal
from lib.storage.yaml_store import load_entities, save_entities

path = Path("agent-state/proposals/active.yaml")
proposals = load_entities(path, Proposal)
p = next(p for p in proposals if p.id == proposal.id)
p.submit_for_review()
save_entities(path, proposals)
```

### 6. Acceptance/Rejection
Major proposals require human approval:
```python
# If accepted
p.accept()

# If rejected
p.reject("Throughput projections not supported by analysis")

# If superseded
p.supersede("proposal-v2-id")
```

## Simulation & Validation Code

For proposals with quantitative claims, **write simulation code to validate**:

```python
# Create simulation code in the proposal directory
# e.g., proposals/cv-intervention/sim/risk_model.py

# Structure:
# proposals/<topic>/
#   sim/
#     __init__.py
#     model.py        # Core simulation logic
#     test_model.py   # Tests for correctness
#     scenarios.py    # Key scenarios to validate
#     results/        # Output data/plots
```

**Best practices:**
- Keep simulation code local to proposal directory (not in lib/)
- Test edge cases and pessimistic scenarios
- Use review skill for code review (correctness is critical!)
- Include sensitivity analysis
- Generate evidence tables/plots for the proposal document

### Mandatory Code Review
Before trusting simulation results, get a second opinion:
```python
from lib.second_opinion import get_second_opinion

code = Path("proposals/topic/sim/model.py").read_text()
critique = get_second_opinion(
    document=code,
    context="Python simulation validating proposal claims. Check for: bugs, math errors, unrealistic assumptions, missing edge cases."
)
```

## Document Quality Checklist
- [ ] Clear problem statement
- [ ] Specific, actionable proposal
- [ ] Rationale explains "why"
- [ ] Alternatives genuinely considered
- [ ] **"What We're NOT Doing" section** - explains rejected approaches to prevent future rabbit holes
- [ ] Risks identified and addressed
- [ ] Open questions acknowledged
- [ ] Links to supporting evidence/research
- [ ] Quantitative claims backed by simulation/analysis
- [ ] If you're referencing other proposals/brainstorms, make sure to link them explicitly
- [ ] If you're referencing other proposals/brainstorms, make to carry over the key ideas and arguments, as well as key charts and diagrams, rather than just linking to them and expecting the reader to go look them up separately.

### 3f. DOCUMENT REJECTED APPROACHES ("What We're NOT Doing")

**Every proposal should explain what approaches were rejected and why.**

This is critical for preventing future engineers from:
- Re-analyzing approaches that have already been proven unworkable
- Missing subtle reasons why an "obvious" solution doesn't work
- Wasting time on dead ends

**Structure your "What We're NOT Doing" section:**

```markdown
## What We're NOT Doing (And Why)

> **Purpose**: Prevent future engineers from going down unproductive paths.

### ❌ NOT: [Rejected Approach Name]

**What it is**: Brief description of the approach.

**Why rejected**:
1. Specific reason #1 with data/evidence
2. Specific reason #2
3. Specific reason #3

**When it might make sense**: Edge cases where this approach could work (if any).
```

**Key principles:**
1. **Be specific** - "doesn't work" is useless; "$725/B100-equiv vs $3 baseline" is useful
2. **Explain the failure mode** - Why does it fail? What breaks?
3. **Include "when it might make sense"** - Edge cases help future readers
4. **Link to analysis** - If there's a deeper analysis, link to it

**Example - WRONG:**
```markdown
## Alternatives Considered
- Niacin: Rejected due to side effects
```

**Example - RIGHT:**
```markdown
## What We're NOT Doing (And Why)

### ❌ NOT: High-Dose Niacin (2g+/day)

**What it is**: Use <supplement> to lower <biomarker> by 20-30%.

**Why rejected**:
1. **Flushing side effects**: 70% of patients experience uncomfortable flushing
   - Extended-release reduces but doesn't eliminate
   - Poor compliance long-term
2. **Limited efficacy**: Only 20-30% reduction vs the drug class's 20-25% plus other benefits
3. **Cardiovascular benefit uncertain**: AIM-HIGH and HPS2-THRIVE trials failed to show outcomes benefit

**When it might make sense**: If the first-line drug is not tolerated and <biomarker> is the sole concern.
```

## Review Requirements

Proposals require **3-4 review passes** before submission:

1. **Pass 1 - Self-review**: Initial self-review
2. **Pass 2 - External review**: External model review (Gemini/GPT/Claude)
3. **Pass 3 - Post-revision review**: Review changes made after feedback
4. **Pass 4 (optional)**: Additional review if needed

### Always Run External Review After Major Changes

**Every significant revision to a proposal MUST be followed by an external review.**

This includes:
- Fixing issues identified in previous reviews
- Adding new approaches or options
- Correcting calculations or physics errors
- Addressing user feedback or concerns
- Adding or removing major sections

**Why this matters:**
- Fixes can introduce new problems
- Corrections to one section may conflict with another
- Physics errors in new calculations need independent validation
- The proposal must remain internally consistent

**Process:**
```bash
# After making significant changes — tri-review for comprehensive validation:
uv run python scripts/tri_review.py proposals/<path>/proposal.md --context "<what_changed>"

# Or single-provider for quick re-check:
uv run python scripts/second_opinion.py proposals/<path>/proposal.md --hint "<what_changed>"
```

**Example workflow:**
1. Make changes based on review feedback
2. Commit changes
3. Run tri-review (or single second opinion for minor edits)
4. Address any new issues raised
5. Repeat until verdict is "viable"

**DO NOT skip this step.** Even if you're confident your changes are correct, the second opinion often catches:
- Subtle physics errors (e.g., wrong emissivity, contact pressure calculations)
- Logical inconsistencies between sections
- Missing implications of changes
- Alternative approaches not considered

### Checking Review Status

Use the helper functions in `lib/document_utils` to check review status:

```python
from lib.document_utils import get_latest_verdict, needs_more_reviews, get_review_history

# Get the latest verdict for a proposal
verdict = get_latest_verdict("proposals/2512-cv-intervention/proposal.md")
print(f"Latest verdict: {verdict}")  # e.g., "unclear", "needs_work", "viable"

# Check if more reviews are needed (default minimum: 3)
if needs_more_reviews("proposals/2511-xyz/proposal.md"):
    print("Needs more reviews")

# Get full review history
history = get_review_history("proposals/2511-xyz/proposal.md")
for review in history:
    print(f"Pass {review['pass_number']}: {review['verdict']} by {review['reviewer']}")
```

**Review verdicts:**
- `viable` - Ready to proceed
- `needs_work` - Has issues that can be fixed
- `fundamentally_flawed` - Major rethink needed
- `promising` - Good direction but incomplete
- `unclear` - Reviewer couldn't determine

### Using Tracked Reviews

```python
from lib.second_opinion import critique_with_tracking

# Auto-saves to reviews/ with sequential numbering and metadata
critique_text, saved_path = critique_with_tracking(
    file_path="proposals/topic/proposal.md",
    context="Technical proposal for cardiovascular risk reduction",
    semantic_hint="feasibility-check",
)
# Creates: proposals/topic/reviews/001-second-opinion-feasibility-check.md
```

### Document Metadata

Create a `.meta.yaml` file when starting a proposal:

```python
from lib.document_utils import create_meta_yaml
from lib.entities.document_metadata import DocType, DocProvenance

create_meta_yaml(
    doc_path="proposals/topic/proposal.md",
    doc_type=DocType.PROPOSAL,
    provenance=DocProvenance.PROPOSAL,
    provenance_why="Proposing PCSK9i therapy for cardiovascular risk reduction",
    summary="Proposal for PCSK9i + lifestyle intervention. Claims 60% LDL reduction. Level A evidence.",
    search_index=["cardiovascular intervention", "PCSK9i therapy", "LDL reduction"],
    tags=["cardiovascular", "pcsk9i", "proposal"],
)
```

## Cross-Referencing

Always use explicit links when referencing other documents:

```markdown
See [analysis findings](sim/FINDINGS.md#key-results) for detailed risk analysis.
This proposal builds on [CV risk brainstorm](../brainstorms/cv-risk-reduction/).
Risk model: [calculate_residual_risk()](sim/model.py:150)
```

Format: `[description](path/to/file.md#section-header)` or `[description](path/to/file.py:line)`

Include in proposal header:
```markdown
## Review History
- Pass 1: Self-review ([001-self-review.md](reviews/001-self-review.md)) - NEEDS WORK
- Pass 2: External review ([002-review.md](reviews/002-review.md)) - VIABLE
- Pass 3: Post-revision ([003-review-updated.md](reviews/003-review-updated.md)) - VIABLE
```

## Diagram Generation

**After completing self-review and external reviews**, generate diagrams to visualize key concepts.

### When to Generate Diagrams

Add diagram generation to your todo list **AFTER**:
1. Self-review is complete
2. At least 2 external reviews are complete
3. Major revisions have been incorporated

This ensures diagrams represent the final, reviewed content - not early drafts.

### Todo List Pattern

```
[ ] Write proposal draft
[ ] Self-review (Pass 1)
[ ] External review (Pass 2)
[ ] Address feedback and revise
[ ] External review (Pass 3)
[ ] Generate diagrams for key concepts    <-- Add after reviews complete
[ ] Insert diagrams into proposal
[ ] Final review and submit
```

### Generating Diagrams

Use `lib.diagram_gen` to create diagrams when helpful. Add them near relevant text with figure captions.

## Keep Looking For Solutions
- If the proposal has unresolved issues or if a second opinion says something isn't feasible, keep brainstorming and researching
- Be relentless about finding solutions to problems, be creative
- Use local and external knowledge bases, research papers, experts, anything you can find
- Search our knowledge base for related brainstorms, proposals, insights
- Think if you can apply ideas from other domains, or change unstated assumptions, etc
- Kick off dedicated brainstorms for hard sub-problems

## Important
- Proposals are about convergence - be specific
- Don't skip the review steps (self-review and external review)
- Link back to source brainstorms and source research, BOM analyses, etc
- Update status as you progress
- Major goals need human sign-off before completing
- Continue to edit the proposal as you go
- Don't leave any stones unturned. Be sure everything is rigorous and up to the highest standard possible.
- Do deep research or deep BOM analysis. Look for pricing, vendors, research papers, anything that can help make the proposal as detailed and specific as possible. _ESPECIALLY_ for technical aspects, and anywhere there is uncertainty and physics risks. We want to be damn sure things are going to work as expected before moving forward.
- **Complete 3+ review passes before submitting proposal**
- **Generate diagrams after reviews are complete, then insert into final proposal**
