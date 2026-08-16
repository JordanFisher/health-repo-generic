#!/usr/bin/env python3
"""
Check which proposals and brainstorms lack second opinions.

This script scans proposals/ and brainstorms/ directories and reports
which documents have reviews and which don't.

Usage:
    uv run python scripts/check_reviews.py [--json]
"""

import argparse
import json
from pathlib import Path


def count_reviews(doc_dir: Path) -> int:
    """Count review files in a document directory."""
    reviews_dir = doc_dir / "reviews"
    if not reviews_dir.exists():
        return 0
    return len(list(reviews_dir.glob("*.md")))


def check_directory(base_dir: Path, doc_type: str) -> list[dict]:
    """Check all documents in a directory for reviews."""
    results = []

    if not base_dir.exists():
        return results

    for doc_dir in sorted(base_dir.iterdir()):
        if not doc_dir.is_dir():
            continue

        # Skip hidden directories
        if doc_dir.name.startswith("."):
            continue

        review_count = count_reviews(doc_dir)

        # Check for main document
        main_doc = None
        for name in ["proposal.md", "README.md"]:
            if (doc_dir / name).exists():
                main_doc = name
                break

        results.append(
            {
                "name": doc_dir.name,
                "type": doc_type,
                "path": str(doc_dir),
                "reviews": review_count,
                "main_doc": main_doc,
                "has_second_opinion": review_count >= 1,
                "meets_requirement": review_count >= 3,  # Writing style requires 3-4 passes
            }
        )

    return results


def main():
    parser = argparse.ArgumentParser(description="Check documents for reviews")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    parser.add_argument(
        "--missing-only", action="store_true", help="Only show docs without reviews"
    )
    args = parser.parse_args()

    repo_root = Path(__file__).parent.parent

    results = []
    results.extend(check_directory(repo_root / "proposals", "proposal"))
    results.extend(check_directory(repo_root / "brainstorms", "brainstorm"))

    if args.missing_only:
        results = [r for r in results if not r["has_second_opinion"]]

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        # Pretty print
        print("=" * 60)
        print("REVIEW STATUS")
        print("=" * 60)

        # Group by type
        for doc_type in ["proposal", "brainstorm"]:
            docs = [r for r in results if r["type"] == doc_type]
            if not docs:
                continue

            print(f"\n{doc_type.upper()}S:")
            print("-" * 40)

            for doc in docs:
                status = "✓" if doc["has_second_opinion"] else "✗"
                full_status = "✓✓" if doc["meets_requirement"] else "  "
                print(f"  {status} {full_status} {doc['name']}: {doc['reviews']} reviews")

        # Summary
        total = len(results)
        has_any = sum(1 for r in results if r["has_second_opinion"])
        meets_req = sum(1 for r in results if r["meets_requirement"])

        print("\n" + "=" * 60)
        print("SUMMARY:")
        print(f"  Total documents: {total}")
        print(f"  With at least 1 review: {has_any}/{total}")
        print(f"  With 3+ reviews (recommended): {meets_req}/{total}")

        if total - has_any > 0:
            print("\n⚠️  Documents needing reviews:")
            for r in results:
                if not r["has_second_opinion"]:
                    print(f"    - {r['type']}: {r['name']}")


if __name__ == "__main__":
    main()
