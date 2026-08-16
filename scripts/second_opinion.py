#!/usr/bin/env python3
"""Second opinion subagent - get external (Gemini) perspective on proposals.

This is a CLI wrapper around lib/second_opinion.py for consistency with other subagents.

By default, proposals are expanded to include all referenced documents as appendices,
giving the reviewer a complete picture of the proposal and its supporting materials.

Usage:
    uv run python scripts/second_opinion.py proposals/2511-xxxxx-name/proposal.md
    uv run python scripts/second_opinion.py proposal.md --hint "cost_analysis"
    uv run python scripts/second_opinion.py proposal.md --dry-run
    uv run python scripts/second_opinion.py proposal.md --no-expand  # Skip expansion
"""

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def _print_phase0_guidance(critique_text: str, doc_path: Path) -> None:
    """Print guidance about adding Phase 0 conditions to scratchpad if applicable."""
    from lib.entities.document_metadata import ReviewVerdict
    from lib.second_opinion import parse_verdict

    verdict = parse_verdict(critique_text)

    # Only print guidance for positive verdicts with conditions
    if verdict not in (
        ReviewVerdict.READY_FOR_PHASE0,
        ReviewVerdict.VIABLE,
        ReviewVerdict.AXIOM_CONDITIONAL,
    ):
        return

    # Find the proposal directory and scratchpad path
    proposal_dir = doc_path.parent
    scratchpad_path = proposal_dir / "scratchpad.md"

    print("\n" + "=" * 60)
    print("PHASE 0 CONDITIONS DETECTED")
    print("=" * 60)

    if verdict == ReviewVerdict.READY_FOR_PHASE0:
        print(f"""
Verdict: READY FOR PHASE 0

The review identified conditions that should be validated experimentally.
Look for sections like "Conditions for Phase 0" or "Phase 0 Validation" in the review above.

**ACTION REQUIRED:**
If you agree with the Phase 0 conditions, add them to the proposal's scratchpad:

    Scratchpad: {scratchpad_path}

Example scratchpad entry:
```markdown
## Phase 0 Validation Conditions (from review YYMM-XXXXX)

1. [Condition 1 from review]
2. [Condition 2 from review]
3. [Condition 3 from review]
```

This ensures conditions are tracked and will be captured in future polish passes.
""")
    elif verdict == ReviewVerdict.VIABLE:
        print("""
Verdict: VIABLE

The proposal passed review with no blocking issues.
No Phase 0 conditions required - ready to implement or already validated.
""")
    elif verdict == ReviewVerdict.AXIOM_CONDITIONAL:
        print(f"""
Verdict: AXIOM CONDITIONAL

The proposal is viable IF stated axioms hold. Look for "Axiom Concerns" in the review.

**ACTION REQUIRED:**
If axiom concerns are addressable, add them to scratchpad as investigation items:

    Scratchpad: {scratchpad_path}
""")


def main():
    parser = argparse.ArgumentParser(
        description="Get Gemini second opinion on a proposal or brainstorm"
    )
    parser.add_argument(
        "document",
        help="Path to document to review (proposal.md or README.md)",
    )
    parser.add_argument(
        "--hint",
        "-H",
        default="second_opinion",
        help="Semantic hint for review filename (e.g., 'cost_analysis')",
    )
    parser.add_argument(
        "--context",
        "-c",
        help="Context about the document (defaults to filename)",
    )
    parser.add_argument(
        "--dry-run",
        "-n",
        action="store_true",
        help="Output critique without creating review entity",
    )
    parser.add_argument(
        "--model",
        "-m",
        help="Model to use (default: from api_config.yaml)",
    )
    parser.add_argument(
        "--provider",
        "-p",
        choices=["gemini", "gpt", "claude"],
        help="Provider for critique: gemini (default), gpt, or claude",
    )
    parser.add_argument(
        "--no-expand",
        action="store_true",
        help="Skip expanding proposal with referenced documents",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=2,
        help="Max depth for link expansion (default: 2)",
    )
    parser.add_argument(
        "--reasoning-effort",
        "-r",
        choices=["low", "medium", "high", "xhigh"],
        default="high",
        help="GPT reasoning effort: low, medium, high (default), xhigh (30+ min)",
    )

    args = parser.parse_args()

    # Initialize session for tracking (required by create_review)
    from lib.session import init_session

    init_session("second-opinion-cli")

    from lib.second_opinion import critique_with_tracking

    doc_path = Path(args.document)
    context = args.context or f"Review of {doc_path.name}"

    # Expand proposal unless --no-expand is set
    review_path = doc_path
    expanded_path = None

    if not args.no_expand:
        try:
            from scripts.expand_proposal import expand_proposal

            # Create expanded version in temp location
            with tempfile.NamedTemporaryFile(mode="w", suffix="_expanded.md", delete=False) as f:
                expanded_path = Path(f.name)

            expand_proposal(doc_path, expanded_path, args.max_depth)
            review_path = expanded_path
            print(f"Expanded proposal ({expanded_path.stat().st_size / 1024:.1f} KB)")
        except Exception as e:
            print(f"Warning: Could not expand proposal: {e}", file=sys.stderr)
            print("Continuing with original document...", file=sys.stderr)

    # Map provider shorthand to actual provider names
    provider_map = {"gemini": "google", "gpt": "openai", "claude": "anthropic"}
    provider = provider_map.get(args.provider) if args.provider else None
    provider_display = args.provider.upper() if args.provider else "Gemini"

    try:
        if args.dry_run:
            # Just get the critique without tracking
            from lib.second_opinion import get_second_opinion

            document = review_path.read_text()
            critique_text = get_second_opinion(
                document,
                context,
                model=args.model,
                provider=provider,
                reasoning_effort=args.reasoning_effort,
            )
            print("\n" + "=" * 60)
            print(f"SECOND OPINION ({provider_display}): {doc_path}")
            print("=" * 60)
            print(critique_text)
        else:
            # Full tracking - use original doc_path for saving review
            # but review_path (expanded) for the actual critique content
            critique_text, saved_path = critique_with_tracking(
                file_path=doc_path,  # Save review to original location
                context=context,
                hint=args.hint,
                model=args.model,
                provider=provider,
                review_content_path=review_path,  # But critique the expanded version
                reasoning_effort=args.reasoning_effort,
            )
            print("\n" + "=" * 60)
            print(f"SECOND OPINION ({provider_display}): {doc_path}")
            print("=" * 60)
            print(f"Review saved to: {saved_path}")
            print("\n" + "-" * 60)
            print(critique_text)

            # Post-review guidance for Phase 0 conditions
            _print_phase0_guidance(critique_text, doc_path)

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error during review: {e}", file=sys.stderr)
        raise
    finally:
        # Clean up expanded file
        if expanded_path and expanded_path.exists():
            try:
                expanded_path.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    main()
