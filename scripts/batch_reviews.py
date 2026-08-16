#!/usr/bin/env python3
"""Batch run second opinions on all deep research reports.

Usage:
    uv run python scripts/batch_reviews.py --provider gemini
    uv run python scripts/batch_reviews.py --provider gpt --reasoning-effort high
    uv run python scripts/batch_reviews.py --provider gemini --parallel 5
"""

import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent


def get_all_reports() -> list[Path]:
    """Get all deep research report paths."""
    reports = list((REPO_ROOT / "deep-research").glob("*/report.md"))
    return sorted(reports)


def run_review(
    report_path: Path,
    provider: str,
    reasoning_effort: str,
    hint: str,
    max_retries: int = 3,
) -> tuple[Path, bool, str]:
    """Run a single review with retry logic. Returns (path, success, message)."""
    cmd = [
        "uv",
        "run",
        "python",
        "scripts/second_opinion.py",
        str(report_path),
        "--provider",
        provider,
        "--hint",
        hint,
        "--reasoning-effort",
        reasoning_effort,
    ]

    timeout = 600 if reasoning_effort == "xhigh" else 300
    last_error = ""

    for attempt in range(max_retries):
        try:
            result = subprocess.run(
                cmd,
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if result.returncode == 0:
                return (report_path, True, "Success")
            else:
                last_error = result.stderr[:200]
                # Don't retry on certain errors
                if "API key" in last_error or "quota" in last_error.lower():
                    break
        except subprocess.TimeoutExpired:
            last_error = f"Timeout (attempt {attempt + 1})"
        except Exception as e:
            last_error = str(e)[:200]

        # Brief pause before retry
        if attempt < max_retries - 1:
            import time

            time.sleep(2)

    return (report_path, False, last_error)


def main():
    parser = argparse.ArgumentParser(description="Batch run second opinions on deep research")
    parser.add_argument(
        "--provider",
        "-p",
        choices=["gemini", "gpt", "claude"],
        default="gemini",
        help="Provider for reviews",
    )
    parser.add_argument(
        "--reasoning-effort",
        "-r",
        choices=["low", "medium", "high", "xhigh"],
        default="high",
        help="GPT reasoning effort",
    )
    parser.add_argument(
        "--parallel",
        "-j",
        type=int,
        default=3,
        help="Number of parallel reviews (default: 3)",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip reports that already have a review from this provider",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=3,
        help="Number of retries for failed reviews (default: 3)",
    )

    args = parser.parse_args()

    reports = get_all_reports()
    print(f"Found {len(reports)} deep research reports")

    # Filter if skipping existing
    if args.skip_existing:
        filtered = []
        for report in reports:
            reviews_dir = report.parent / "reviews"
            if not reviews_dir.exists():
                filtered.append(report)
                continue
            # Check if any review from this provider exists
            existing = list(reviews_dir.glob(f"*_{args.provider}*.md"))
            if not existing:
                filtered.append(report)
        reports = filtered
        print(f"After filtering existing: {len(reports)} reports to review")

    if not reports:
        print("No reports to review")
        return

    hint = f"{args.provider}_review"

    # Run reviews
    completed = 0
    failed = 0

    with ThreadPoolExecutor(max_workers=args.parallel) as executor:
        futures = {
            executor.submit(
                run_review, report, args.provider, args.reasoning_effort, hint, args.retries
            ): report
            for report in reports
        }

        for future in as_completed(futures):
            report_path, success, message = future.result()
            completed += 1

            if success:
                print(f"[{completed}/{len(reports)}] ✓ {report_path.parent.name}")
            else:
                failed += 1
                print(f"[{completed}/{len(reports)}] ✗ {report_path.parent.name}: {message}")

    print(f"\nCompleted: {len(reports) - failed}/{len(reports)} successful")
    if failed:
        print(f"Failed: {failed}")


if __name__ == "__main__":
    main()
