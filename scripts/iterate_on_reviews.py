#!/usr/bin/env python3
"""Iterate on deep research reports using reviewer feedback.

This script takes a report + reviews and uses Claude to create an improved draft
that intelligently merges reviewer feedback while preserving disagreements.

Usage:
    uv run python scripts/iterate_on_reviews.py deep-research/2512-xxx-topic/
    uv run python scripts/iterate_on_reviews.py deep-research/2512-xxx-topic/ --model opus
    uv run python scripts/iterate_on_reviews.py --all --parallel 3
"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import anthropic
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

from lib.api_config import get_model_config  # noqa: E402

DEFAULT_MODEL = get_model_config("primary").model

# Load .env for API keys
load_dotenv(REPO_ROOT / ".env")


def load_profile() -> str:
    """Load the user's health profile."""
    profile_path = REPO_ROOT / "PROFILE.md"
    if profile_path.exists():
        return profile_path.read_text()
    return ""


def get_reviews(research_dir: Path) -> list[tuple[str, str]]:
    """Get all reviews for a research report, returns list of (provider, content)."""
    reviews_dir = research_dir / "reviews"
    if not reviews_dir.exists():
        return []

    reviews = []
    for review_file in sorted(reviews_dir.glob("*.md")):
        content = review_file.read_text()
        # Extract provider from filename (e.g., 2512-xxx_review_gemini_review_1.md)
        name = review_file.stem
        if "_gemini_" in name:
            provider = "Gemini"
        elif "_gpt_" in name or "_openai_" in name:
            provider = "GPT"
        elif "_claude_" in name:
            provider = "Claude"
        else:
            provider = "Unknown"
        reviews.append((provider, content))

    return reviews


def iterate_on_report(
    research_dir: Path,
    model: str = DEFAULT_MODEL,
    dry_run: bool = False,
) -> tuple[Path, bool, str]:
    """Use Claude to iterate on a report based on reviews.

    Returns (path, success, message).
    """
    report_path = research_dir / "report.md"
    draft_path = research_dir / "report_draft.md"

    if not report_path.exists():
        return (research_dir, False, "No report.md found")

    reviews = get_reviews(research_dir)
    if not reviews:
        return (research_dir, False, "No reviews found")

    # Load current report
    report_content = report_path.read_text()

    # Check if already iterated (has Review History section)
    if "## Review History" in report_content and "## Critiques Considered" in report_content:
        return (research_dir, True, "Already iterated")

    # Save draft if not already saved
    if not draft_path.exists():
        draft_path.write_text(report_content)

    # Load profile
    profile = load_profile()

    # Build review summary
    review_text = ""
    for provider, content in reviews:
        review_text += f"\n\n---\n## Review from {provider}\n\n{content}"

    # Build prompt for Claude
    prompt = f"""You are a health research analyst helping iterate on a deep research report based on reviewer feedback.

## Context: the user's Health Profile

{profile}

## Key Context

- **cost sensitivity is set in the profile** - insurance/cost should not factor into treatment decisions
- **Lab timing matters** - check whether lab values were measured before or after interventions started
- **Profile may be unusual** - read `PROFILE.md`. Generic guidelines may not apply.

---

## Original Report

{report_content}

---

## Reviewer Feedback

{review_text}

---

## Your Task

Create an improved version of the report that:

1. **Addresses valid critiques** - Fix genuine issues the reviewers identified
2. **Preserves disagreements** - If you disagree with a reviewer, DON'T just change your position. Instead:
   - Keep your original recommendation (if still warranted)
   - Add a "## Critiques Considered" section documenting:
     - What the reviewer said
     - Why you disagree
     - Your reasoning with evidence
3. **Add Review History** - At the end, add a section like:
   ```
   ## Review History

   | Pass | Reviewer | Verdict | Key Changes |
   |------|----------|---------|-------------|
   | 1 | Gemini | NEEDS WORK | Summary of changes made |
   | 1 | GPT | VIABLE | Minor adjustments |

   Draft version preserved at: report_draft.md
   ```

## Critical Guidance

- **You are the primary researcher**, not a secretary for reviewers
- **Reviewers often apply generic guidelines** that may not fit the user's unusual profile (the relevant biomarker, their genetic variants, specific symptom patterns)
- Reviewers can be wrong - apply your own medical/scientific reasoning
- **Even if multiple reviewers agree**, they may be applying the same flawed generic logic. Evaluate whether their critique actually applies to the user's specific situation.
- If the original report had profile-specific reasoning that reviewers ignored, **defend that reasoning**
- If reviewers disagree with each other → use your judgment, document the disagreement
- Be specific about what you changed and why
- Preserve the original structure and sections where possible
- **Err toward maintaining well-reasoned original positions** rather than flip-flopping to satisfy reviewers

## Example Disagreement Handling

If a reviewer says "<supplement> may increase <biomarker> by 54%" but the evidence is weak:

```markdown
## Critiques Considered

### Gemini: "<Supplement> may increase <biomarker> by 54%"
**My position**: I maintain AGE is worth considering despite this signal.
**Reasoning**: The 54% figure comes from a subgroup analysis with high heterogeneity (I²=78%).
The primary meta-analysis showed no significant effect (p=0.34). Given the user's
specific profile, the BP reduction benefits may outweigh this uncertain risk.
**Resolution**: Added caution note but kept conditional recommendation.
```

Output ONLY the complete updated report markdown. Do not include any preamble or explanation outside the report.
"""

    if dry_run:
        print(f"Would iterate on: {research_dir.name}")
        print(f"Reviews: {[r[0] for r in reviews]}")
        return (research_dir, True, "Dry run")

    # Call Claude
    try:
        client = anthropic.Anthropic()
        message = client.messages.create(
            model=model,
            max_tokens=16000,
            messages=[{"role": "user", "content": prompt}],
        )

        updated_report = message.content[0].text

        # Validate we got something reasonable
        if len(updated_report) < 1000:
            return (research_dir, False, "Response too short")

        if "## TLDR" not in updated_report and "## Key Findings" not in updated_report:
            return (research_dir, False, "Missing expected sections")

        # Write updated report
        report_path.write_text(updated_report)

        return (research_dir, True, f"Updated ({len(reviews)} reviews)")

    except Exception as e:
        return (research_dir, False, str(e)[:100])


def get_all_research_dirs() -> list[Path]:
    """Get all deep research directories."""
    research_root = REPO_ROOT / "deep-research"
    dirs = [d for d in research_root.iterdir() if d.is_dir() and (d / "report.md").exists()]
    return sorted(dirs)


def main():
    parser = argparse.ArgumentParser(
        description="Iterate on deep research reports using reviewer feedback"
    )
    parser.add_argument(
        "research_dir",
        nargs="?",
        help="Path to specific research directory",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all research directories",
    )
    parser.add_argument(
        "--model",
        "-m",
        default=DEFAULT_MODEL,
        help=f"Claude model to use (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--parallel",
        "-j",
        type=int,
        default=3,
        help="Number of parallel iterations (default: 3)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without making changes",
    )
    parser.add_argument(
        "--skip-iterated",
        action="store_true",
        default=True,
        help="Skip reports that already have Review History (default: True)",
    )
    parser.add_argument(
        "--require-both",
        action="store_true",
        help="Only process reports that have both Gemini and GPT reviews",
    )

    args = parser.parse_args()

    if args.research_dir:
        research_dirs = [Path(args.research_dir)]
    elif args.all:
        research_dirs = get_all_research_dirs()
    else:
        parser.print_help()
        sys.exit(1)

    # Filter to only those with reviews
    filtered_dirs = []
    for d in research_dirs:
        reviews = get_reviews(d)
        if not reviews:
            continue

        if args.require_both:
            providers = {r[0] for r in reviews}
            if "Gemini" not in providers or "GPT" not in providers:
                continue

        filtered_dirs.append(d)

    print(f"Found {len(filtered_dirs)} research directories with reviews")

    if not filtered_dirs:
        print("No directories to process")
        return

    # Process
    completed = 0
    failed = 0
    skipped = 0

    with ThreadPoolExecutor(max_workers=args.parallel) as executor:
        futures = {
            executor.submit(iterate_on_report, d, args.model, args.dry_run): d
            for d in filtered_dirs
        }

        for future in as_completed(futures):
            research_dir, success, message = future.result()
            completed += 1

            if message == "Already iterated":
                skipped += 1
                print(f"[{completed}/{len(filtered_dirs)}] ⏭ {research_dir.name}: {message}")
            elif success:
                print(f"[{completed}/{len(filtered_dirs)}] ✓ {research_dir.name}: {message}")
            else:
                failed += 1
                print(f"[{completed}/{len(filtered_dirs)}] ✗ {research_dir.name}: {message}")

    print(f"\nCompleted: {len(filtered_dirs) - failed - skipped} updated")
    print(f"Skipped: {skipped} (already iterated)")
    if failed:
        print(f"Failed: {failed}")


if __name__ == "__main__":
    main()
