#!/usr/bin/env python3
"""Self-critique subagent - automatically critique proposals and brainstorms.

Uses the Anthropic API to perform rigorous self-critique of documents,
identifying weaknesses, gaps, and areas for improvement.

Usage:
    # Critique a proposal
    uv run python scripts/self_critique.py proposals/2511-xxxxx-name/proposal.md

    # Critique a brainstorm
    uv run python scripts/self_critique.py brainstorms/2511-xxxxx-name/README.md

    # Critique with specific focus areas
    uv run python scripts/self_critique.py proposal.md --focus "cost,timeline,technical"

    # Output critique without creating review entity
    uv run python scripts/self_critique.py proposal.md --dry-run

    # Adversarial mode (more aggressive critique)
    uv run python scripts/self_critique.py proposal.md --adversarial
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.api_config import get_model_config
from lib.create import create_review
from lib.entities.review import ReviewType
from lib.id import generate_id
from lib.session import get_provenance, init_session

REPO_ROOT = Path(__file__).parent.parent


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


def get_document_type(path: Path) -> str:
    """Determine if document is a proposal, brainstorm, or other."""
    path_str = str(path)
    if "proposals/" in path_str:
        return "proposal"
    elif "brainstorms/" in path_str:
        return "brainstorm"
    else:
        return "document"


def run_critique(
    document_content: str,
    document_path: Path,
    focus_areas: list[str] | None = None,
    adversarial: bool = False,
) -> tuple[str, str, str]:
    """
    Run Claude critique on a document.

    Returns: (critique_text, verdict, summary)
    """
    import anthropic

    doc_type = get_document_type(document_path)

    focus_section = ""
    if focus_areas:
        focus_section = f"""
## Focus Areas
Pay special attention to these aspects:
{chr(10).join(f'- {area}' for area in focus_areas)}
"""

    mode_instruction = ""
    if adversarial:
        mode_instruction = """
## Critique Mode: ADVERSARIAL
Be aggressive. Assume the author is overconfident. Look for:
- Claims without evidence
- Hand-waving over hard problems
- Optimistic assumptions presented as facts
- Missing risk analysis
- "And then a miracle occurs" steps
"""
    else:
        mode_instruction = """
## Critique Mode: CONSTRUCTIVE
Be rigorous but fair. Identify weaknesses while acknowledging strengths.
"""

    prompt = f"""You are a rigorous technical reviewer critiquing a {doc_type}.

{mode_instruction}
{focus_section}

## Document to Critique
Path: {document_path}

```
{document_content}
```

## Your Task
Provide a thorough self-critique covering:

1. **Unsupported Claims**: Identify assertions that lack evidence or references
2. **Technical Gaps**: Missing analysis, calculations, or specifications
3. **Risk Blindspots**: Risks not adequately addressed
4. **Alternative Approaches**: Options that weren't considered
5. **Feasibility Concerns**: Anything that seems unrealistic or optimistic
6. **Dependencies**: Unstated assumptions or external requirements
7. **Priority Fixes**: Top 3-5 specific improvements needed

## Response Format
Structure your response EXACTLY as follows:

### Verdict
One of: viable | needs_improvement | fundamentally_flawed

### Summary
2-3 sentence overall assessment.

### Detailed Critique

#### Unsupported Claims
- [List specific claims that need evidence]

#### Technical Gaps
- [List missing technical details]

#### Risk Blindspots
- [List unaddressed risks]

#### Alternative Approaches Missed
- [List alternatives not considered]

#### Feasibility Concerns
- [List concerns about achievability]

#### Dependencies
- [List unstated assumptions]

### Priority Fixes
1. [Most important fix]
2. [Second most important]
3. [Third most important]
(up to 5 items)

Provide your critique:"""

    # Use primary model (Claude) for self-critique since we use Anthropic client
    # Second opinion uses Gemini for external perspective
    critique_config = get_model_config("primary")
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=critique_config.model,
        max_tokens=critique_config.max_tokens,
        system="You are a rigorous technical reviewer. Be specific, cite evidence, and prioritize actionable feedback.",
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.content[0].text

    # Parse verdict and summary from response
    verdict = "needs_improvement"  # default
    summary = ""

    lines = response_text.split("\n")
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("### verdict"):
            # Next non-empty line is the verdict
            for j in range(i + 1, min(i + 5, len(lines))):
                verdict_line = lines[j].strip().lower()
                if verdict_line in ["viable", "needs_improvement", "fundamentally_flawed"]:
                    verdict = verdict_line
                    break
                elif "viable" in verdict_line:
                    verdict = "viable"
                    break
                elif "fundamentally" in verdict_line or "flawed" in verdict_line:
                    verdict = "fundamentally_flawed"
                    break
                elif "needs" in verdict_line or "improvement" in verdict_line:
                    verdict = "needs_improvement"
                    break

        if line.strip().lower().startswith("### summary"):
            # Collect lines until next ### section
            summary_lines = []
            for j in range(i + 1, len(lines)):
                if lines[j].strip().startswith("###"):
                    break
                if lines[j].strip():
                    summary_lines.append(lines[j].strip())
            summary = " ".join(summary_lines)[:500]  # Limit summary length

    return response_text, verdict, summary


def self_critique(
    document_path: str,
    focus_areas: list[str] | None = None,
    adversarial: bool = False,
    dry_run: bool = False,
    conversation_id: str | None = None,
) -> dict:
    """
    Run self-critique on a document and optionally create a review entity.

    Args:
        document_path: Path to document to critique
        focus_areas: Optional list of areas to focus on
        adversarial: Use aggressive critique mode
        dry_run: Don't create review entity, just output critique
        conversation_id: Session ID for provenance

    Returns:
        Dict with critique results and review entity info
    """
    # Read document
    content, path = read_document(document_path)

    # Run critique
    critique_text, verdict, summary = run_critique(content, path, focus_areas, adversarial)

    result = {
        "document_path": str(path),
        "critique": critique_text,
        "verdict": verdict,
        "summary": summary,
        "review_id": None,
        "review_path": None,
    }

    if dry_run:
        return result

    # Create review entity
    session_id = conversation_id or generate_id()
    init_session(session_id)

    doc_type = get_document_type(path)
    mode_hint = "adversarial" if adversarial else "self"

    # Get model name from config for tracking
    model_config = get_model_config("primary")

    review = create_review(
        source_document=str(path),
        review_content=critique_text,
        review_type=ReviewType.SELF_CRITIQUE,
        provenance=get_provenance(f"Self-critique of {doc_type}"),
        provenance_why=f"Automated self-critique to identify weaknesses in {path.name}",
        model=model_config.model,
        verdict=verdict,
        summary=summary,
        hint=f"{mode_hint}_critique",
        tags=["self-critique", "automated"],
    )

    result["review_id"] = review.id
    result["review_path"] = review.document_path

    return result


def self_critique_sync(
    document_path: str,
    focus_areas: list[str] | None = None,
    adversarial: bool = False,
    dry_run: bool = False,
    conversation_id: str | None = None,
) -> dict:
    """Synchronous wrapper for self_critique (kept for API compatibility)."""
    return self_critique(document_path, focus_areas, adversarial, dry_run, conversation_id)


def main():
    parser = argparse.ArgumentParser(description="Run self-critique on a proposal or brainstorm")
    parser.add_argument(
        "document",
        help="Path to document to critique (proposal.md or README.md)",
    )
    parser.add_argument(
        "--focus",
        "-f",
        help="Comma-separated focus areas (e.g., 'cost,timeline,technical')",
    )
    parser.add_argument(
        "--adversarial",
        "-a",
        action="store_true",
        help="Use adversarial critique mode (more aggressive)",
    )
    parser.add_argument(
        "--dry-run",
        "-n",
        action="store_true",
        help="Output critique without creating review entity",
    )
    parser.add_argument(
        "--session",
        "-s",
        help="Session ID for provenance tracking",
    )

    args = parser.parse_args()

    focus_areas = None
    if args.focus:
        focus_areas = [f.strip() for f in args.focus.split(",")]

    try:
        result = self_critique_sync(
            args.document,
            focus_areas=focus_areas,
            adversarial=args.adversarial,
            dry_run=args.dry_run,
            conversation_id=args.session,
        )

        print("\n" + "=" * 60)
        print(f"SELF-CRITIQUE: {result['document_path']}")
        print("=" * 60)
        print(f"\nVerdict: {result['verdict'].upper()}")
        print(f"Summary: {result['summary']}")

        if result["review_id"]:
            print(f"\nReview created: {result['review_id']}")
            print(f"Review file: {result['review_path']}")

        print("\n" + "-" * 60)
        print("FULL CRITIQUE:")
        print("-" * 60)
        print(result["critique"])

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error during critique: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
