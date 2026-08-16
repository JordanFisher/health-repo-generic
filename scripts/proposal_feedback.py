#!/usr/bin/env python3
"""Proposal feedback script for writing quality and structure critique.

Unlike self_critique.py (which focuses on technical flaws), this script
evaluates writing quality, structure adherence, clarity, and polish.

Used by the polish subagent to iterate proposals until they reach "viable" quality.

IMPORTANT: The --original flag is REQUIRED. This ensures the completeness critic
always compares against the original draft to catch omissions. When iterating,
always pass the same original (the pre-polish draft), not intermediate versions.

Usage:
    # Standard usage (compare polished against original draft)
    uv run python scripts/proposal_feedback.py proposal.md --original draft.md

    # Include scratchpad as authoritative reference (recommended)
    uv run python scripts/proposal_feedback.py proposal.md --original draft.md --scratchpad scratchpad.md

    # With custom criteria emphasis
    uv run python scripts/proposal_feedback.py proposal.md --original draft.md --emphasis "conciseness,terminology"

    # Dry run (no review entity created)
    uv run python scripts/proposal_feedback.py proposal.md --original draft.md --dry-run

    # Output as JSON
    uv run python scripts/proposal_feedback.py proposal.md --original draft.md --json

    # Skip completeness check (not recommended, use only for quick iteration)
    uv run python scripts/proposal_feedback.py proposal.md --skip-completeness
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.api_config import get_model_config
from lib.create import create_review
from lib.entities.review import ReviewType
from lib.id import generate_id
from lib.session import get_provenance, init_session

REPO_ROOT = Path(__file__).parent.parent

# The proposal template structure that polish aims for
PROPOSAL_TEMPLATE = """
## Expected Proposal Structure

1. **TL;DR** (3-5 bullets) - Executive summary, should highlight the most important points and decisions, especially if there are major insights
2. **Terminology** - Key terms defined before main content
3. **Goals & Requirements** - What success looks like
4. **Axioms** - Assumptions reviewers accept as true
5. **Constraints** - Hard requirements that must be satisfied
6. **Architecture Overview** - High-level with diagram
7. **[Domain Sections]** - Detailed exposition
8. **Financial Model** - Summary with link to code
9. **Risks & Mitigations** - Table format
10. **Alternatives Considered** - Brief, what to avoid
11. **Open Questions** - What needs human decision
12. **References** - Links to brainstorms, research, docs
"""

FEEDBACK_CRITERIA = """
## Feedback Criteria

Evaluate the proposal on these dimensions:

### 1. Clarity (weight: HIGH)
- Does the writing lead with the most important insights and decisions?
- Is each section easy to understand on first read?
- Are technical concepts explained before being used?
- Is there unnecessary jargon or acronyms without definitions?
- Are sentences direct and active voice?

### 2. Conciseness (weight: HIGH)
- Is there redundant content that could be cut?
- Are there verbose explanations that could be tightened?
- Is review history or debate embedded in the main text?
- Are there tangents that don't serve the reader?

### 3. Structure Adherence (weight: MEDIUM)
- Does the document follow the expected template structure?
- Are sections in the expected order?
- Is the TL;DR actually a summary (not just intro text)?
- Are axioms clearly separated from requirements?

### 4. Terminology Consistency (weight: MEDIUM)
- Are key terms used consistently throughout?
- Are there conflicting definitions or usages?
- Is terminology introduced in the Terminology section?

### 5. Completeness (weight: MEDIUM)
- Are all template sections present?
- Are claims supported by references or data?
- Are there "TODO" placeholders that need resolution?
- Are financial claims backed by models?

### 6. Reference Quality (weight: LOW)
- Do internal links work (brainstorms, proposals, deep-research)?
- Are external claims cited?
- Are insights referenced where appropriate?

### 7. Visual Clarity (weight: LOW)
- Are diagrams/images present where they would help?
- Are tables used effectively for comparisons?
- Is formatting consistent (headers, lists, emphasis)?
"""

COMPLETENESS_PROMPT = """You are reviewing a polished version of a proposal to ensure nothing important was lost during the polish process.

## Context

The author has taken an original proposal (which may have had review feedback, debates, caveats, etc.) and created a cleaner "polished" version. Your job is to identify anything important that was in the original but is MISSING from the polished version.

## What to Look For

**Critical omissions:**
- Technical caveats or warnings that protect against misuse
- Risk mitigations that were discussed but not carried forward
- Quantitative thresholds or specifications that became vague
- Edge cases or failure modes that were explicitly addressed
- Key assumptions or constraints that informed the design
- References to other proposals or insights that provide important context
- Open questions that should be preserved (not silently dropped)
- Alternative approaches that were considered and rejected (with reasons)
- Tables comparing options or showing data
- Unique architectural insights or decisions with rationale

**Less critical but worth noting:**
- Supporting evidence that was simplified away
- Useful cross-references to other documents
- Historical context that explains "why" decisions were made

## What NOT to flag

- Removal of review history / debate (that's appropriate)
- Tightening of verbose prose (that's the point of polish)
- Reorganization of content (as long as nothing lost)
- Removal of redundant content

## Original Proposal

```markdown
{original_content}
```
{scratchpad_section}
## Polished Proposal

```markdown
{polished_content}
```

## Your Task

Compare the original and polished versions carefully. {scratchpad_instruction}List any important omissions from the polished version.

## Response Format

### Verdict
One of: complete | minor_omissions | critical_omissions

- **complete**: Polished version preserves all important content
- **minor_omissions**: Some useful details were lost but nothing critical
- **critical_omissions**: Important technical content, caveats, or decisions were lost

### Critical Omissions (if any)
For each critical omission:
- **What's missing:** [description]
- **Why it matters:** [impact of the omission]
- **Where to add it:** [suggested location in polished version]
- **Type:** [table | insight | architecture | numbers | decision]

### Minor Omissions (if any)
Brief list of less critical but potentially useful content that was lost.

### Summary
1-2 sentence overall assessment of completeness.

Provide your completeness analysis:"""


def read_document(doc_path: str) -> tuple[str, Path]:
    """Read document content and resolve path."""
    path = Path(doc_path)
    if not path.is_absolute():
        path = REPO_ROOT / path

    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    with open(path) as f:
        content = f.read()

    return content, path


def run_completeness_check(
    original_content: str,
    polished_content: str,
    original_path: Path,
    polished_path: Path,
    scratchpad_content: str | None = None,
) -> tuple[str, str, str]:
    """
    Compare original vs polished proposal for omissions.

    Returns: (feedback_text, verdict, summary)
    """
    import anthropic

    # Build scratchpad section if provided
    scratchpad_section = ""
    scratchpad_instruction = ""
    if scratchpad_content:
        scratchpad_section = f"""

## Scratchpad (AUTHORITATIVE - latest decisions)

The scratchpad contains the most recent decisions and corrections. If scratchpad conflicts with the original proposal, scratchpad is authoritative. ALL decisions in scratchpad MUST be reflected in the polished version.

```markdown
{scratchpad_content}
```
"""
        scratchpad_instruction = (
            "Pay special attention to ensuring ALL scratchpad decisions are captured. "
        )

    prompt = COMPLETENESS_PROMPT.format(
        original_content=original_content,
        polished_content=polished_content,
        scratchpad_section=scratchpad_section,
        scratchpad_instruction=scratchpad_instruction,
    )

    # Use primary model for completeness check
    primary_config = get_model_config("primary")
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=primary_config.model,
        max_tokens=primary_config.max_tokens,
        system="You are a meticulous reviewer ensuring nothing important is lost during document revision. Be thorough but fair - don't flag intentional simplification as loss.",
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.content[0].text

    # Parse verdict and summary from response
    verdict = "minor_omissions"  # default
    summary = ""

    lines = response_text.split("\n")
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("### verdict"):
            for j in range(i + 1, min(i + 5, len(lines))):
                verdict_line = lines[j].strip().lower()
                if "complete" in verdict_line and "omission" not in verdict_line:
                    verdict = "complete"
                    break
                elif "critical" in verdict_line:
                    verdict = "critical_omissions"
                    break
                elif "minor" in verdict_line:
                    verdict = "minor_omissions"
                    break

        if line.strip().lower().startswith("### summary"):
            summary_lines = []
            for j in range(i + 1, len(lines)):
                if lines[j].strip().startswith("###"):
                    break
                if lines[j].strip():
                    summary_lines.append(lines[j].strip())
            summary = " ".join(summary_lines)[:500]

    return response_text, verdict, summary


def run_feedback(
    document_content: str,
    document_path: Path,
    emphasis: list[str] | None = None,
) -> tuple[str, str, str]:
    """
    Run writing/structure feedback on a document.

    Returns: (feedback_text, verdict, summary)
    """
    import anthropic

    emphasis_section = ""
    if emphasis:
        emphasis_section = f"""
## Emphasis Areas
Pay special attention to these criteria (user-specified):
{chr(10).join(f'- **{area}**' for area in emphasis)}
"""

    prompt = f"""You are an expert technical editor reviewing a proposal for clarity, structure, and polish.

{PROPOSAL_TEMPLATE}

{FEEDBACK_CRITERIA}

{emphasis_section}

## Document to Review
Path: {document_path}

```markdown
{document_content}
```

## Your Task

Provide detailed feedback on writing quality and structure. Focus on making the document
clearer, more concise, and easier for a reader to understand quickly.

DO NOT focus on:
- Technical correctness (that's for second opinion reviews)
- Whether the approach will work (that's for technical reviews)

DO focus on:
- How well the document communicates its ideas
- Whether a reader can quickly understand the proposal
- Structure and organization
- Writing quality

## Response Format

Structure your response EXACTLY as follows:

### Verdict
One of: viable | needs_polish | needs_restructure

- **viable**: Document is clear, well-structured, ready for technical review
- **needs_polish**: Minor improvements needed (tighten prose, fix terminology, add missing refs)
- **needs_restructure**: Major structural issues (wrong order, missing sections, embedded debates)

### Summary
2-3 sentence assessment of overall writing quality and what's most needed.

### Section-by-Section Feedback

For each major section, provide:
- What works well
- Specific improvements needed
- Suggested rewrites for unclear passages (show don't tell)

### Priority Improvements
1. [Most impactful change for clarity]
2. [Second most impactful]
3. [Third most impactful]

### Line-Level Issues
List specific lines/passages that need attention:
- Line X: [issue] → [suggested fix]
- Line Y: [issue] → [suggested fix]
(up to 10 items)

Provide your feedback:"""

    # Use primary (Claude) model for writing feedback - we want consistency with author's style
    primary_config = get_model_config("primary")
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=primary_config.model,
        max_tokens=primary_config.max_tokens,
        system="You are an expert technical editor. Focus on clarity, conciseness, and structure. Be specific and provide concrete suggestions.",
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.content[0].text

    # Parse verdict and summary from response
    verdict = "needs_polish"  # default
    summary = ""

    lines = response_text.split("\n")
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("### verdict"):
            for j in range(i + 1, min(i + 5, len(lines))):
                verdict_line = lines[j].strip().lower()
                if "viable" in verdict_line and "needs" not in verdict_line:
                    verdict = "viable"
                    break
                elif "needs_restructure" in verdict_line or "restructure" in verdict_line:
                    verdict = "needs_restructure"
                    break
                elif "needs_polish" in verdict_line or "polish" in verdict_line:
                    verdict = "needs_polish"
                    break

        if line.strip().lower().startswith("### summary"):
            summary_lines = []
            for j in range(i + 1, len(lines)):
                if lines[j].strip().startswith("###"):
                    break
                if lines[j].strip():
                    summary_lines.append(lines[j].strip())
            summary = " ".join(summary_lines)[:500]

    return response_text, verdict, summary


def proposal_feedback(
    document_path: str,
    emphasis: list[str] | None = None,
    original_path: str | None = None,
    scratchpad_path: str | None = None,
    dry_run: bool = False,
    conversation_id: str | None = None,
) -> dict:
    """
    Run writing/structure feedback on a proposal.

    Args:
        document_path: Path to proposal to review (polished version if comparing)
        emphasis: Optional list of criteria to emphasize
        original_path: Optional path to original proposal for completeness check
        scratchpad_path: Optional path to scratchpad.md (authoritative for latest decisions)
        dry_run: Don't create review entity
        conversation_id: Session ID for provenance

    Returns:
        Dict with feedback results (includes completeness if original provided)
    """
    content, path = read_document(document_path)

    # Run writing/structure feedback
    feedback_text, verdict, summary = run_feedback(content, path, emphasis)

    result = {
        "document_path": str(path),
        "feedback": feedback_text,
        "verdict": verdict,
        "summary": summary,
        "review_id": None,
        "review_path": None,
        "completeness": None,
    }

    # Run completeness check if original provided
    if original_path:
        original_content, orig_path = read_document(original_path)

        # Read scratchpad if provided
        scratchpad_content = None
        if scratchpad_path:
            try:
                scratchpad_content, _ = read_document(scratchpad_path)
            except FileNotFoundError:
                pass  # Scratchpad is optional

        comp_feedback, comp_verdict, comp_summary = run_completeness_check(
            original_content, content, orig_path, path, scratchpad_content
        )
        result["completeness"] = {
            "original_path": str(orig_path),
            "scratchpad_path": scratchpad_path,
            "feedback": comp_feedback,
            "verdict": comp_verdict,
            "summary": comp_summary,
        }

    if dry_run:
        return result

    # Create review entity
    session_id = conversation_id or generate_id()
    init_session(session_id)

    model_config = get_model_config("primary")

    # Combine summaries if completeness check was run
    combined_summary = summary
    if result["completeness"]:
        combined_summary = f"Writing: {summary} | Completeness: {result['completeness']['summary']}"

    review = create_review(
        source_document=str(path),
        review_content=feedback_text,
        review_type=ReviewType.SELF_CRITIQUE,
        provenance=get_provenance("Polish feedback on proposal"),
        provenance_why=f"Writing/structure review to improve clarity of {path.name}",
        model=model_config.model,
        verdict=verdict,
        summary=combined_summary[:500],
        hint="polish_feedback",
        tags=["polish", "writing-quality", "automated"],
    )

    result["review_id"] = review.id
    result["review_path"] = review.document_path

    return result


def proposal_feedback_sync(
    document_path: str,
    emphasis: list[str] | None = None,
    original_path: str | None = None,
    scratchpad_path: str | None = None,
    dry_run: bool = False,
    conversation_id: str | None = None,
) -> dict:
    """Synchronous wrapper (for API compatibility)."""
    return proposal_feedback(
        document_path, emphasis, original_path, scratchpad_path, dry_run, conversation_id
    )


def main():
    parser = argparse.ArgumentParser(
        description="Get writing/structure feedback on a proposal",
        epilog="NOTE: --original is required unless --skip-completeness is set. "
        "When iterating on a polished document, always compare against the ORIGINAL "
        "draft, not intermediate versions.",
    )
    parser.add_argument(
        "document",
        help="Path to proposal to review (the polished version)",
    )
    parser.add_argument(
        "--original",
        "-o",
        help="Path to original draft for completeness comparison (REQUIRED unless --skip-completeness)",
    )
    parser.add_argument(
        "--scratchpad",
        "-S",
        help="Path to scratchpad.md (authoritative for latest decisions - will flag if decisions not captured)",
    )
    parser.add_argument(
        "--skip-completeness",
        action="store_true",
        help="Skip completeness check (not recommended - use only for quick iteration on writing style)",
    )
    parser.add_argument(
        "--emphasis",
        "-e",
        help="Comma-separated criteria to emphasize (e.g., 'conciseness,terminology')",
    )
    parser.add_argument(
        "--dry-run",
        "-n",
        action="store_true",
        help="Output feedback without creating review entity",
    )
    parser.add_argument(
        "--json",
        "-j",
        action="store_true",
        help="Output as JSON",
    )
    parser.add_argument(
        "--session",
        "-s",
        help="Session ID for provenance tracking",
    )

    args = parser.parse_args()

    # Validate that --original is provided unless --skip-completeness is set
    if not args.original and not args.skip_completeness:
        parser.error(
            "--original is required for completeness checking. "
            "Use --skip-completeness to skip (not recommended)."
        )

    emphasis = None
    if args.emphasis:
        emphasis = [e.strip() for e in args.emphasis.split(",")]

    try:
        result = proposal_feedback_sync(
            args.document,
            emphasis=emphasis,
            original_path=args.original,  # Will be None if --skip-completeness
            scratchpad_path=args.scratchpad,
            dry_run=args.dry_run,
            conversation_id=args.session,
        )

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print("\n" + "=" * 60)
            print(f"POLISH FEEDBACK: {result['document_path']}")
            print("=" * 60)
            print(f"\nWriting Verdict: {result['verdict'].upper()}")
            print(f"Summary: {result['summary']}")

            if result["completeness"]:
                print(f"\nCompleteness Verdict: {result['completeness']['verdict'].upper()}")
                print(f"Completeness Summary: {result['completeness']['summary']}")

            if result["review_id"]:
                print(f"\nReview created: {result['review_id']}")
                print(f"Review file: {result['review_path']}")

            print("\n" + "-" * 60)
            print("WRITING FEEDBACK:")
            print("-" * 60)
            print(result["feedback"])

            if result["completeness"]:
                print("\n" + "-" * 60)
                print("COMPLETENESS FEEDBACK:")
                print("-" * 60)
                print(result["completeness"]["feedback"])

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error during feedback: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
