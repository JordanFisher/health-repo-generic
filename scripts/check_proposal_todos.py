#!/usr/bin/env python3
"""Check for TODO comments in proposals.

On commit: Warns if TODOs exist (doesn't block)
On push: Blocks if TODOs exist

Usage:
    uv run python scripts/check_proposal_todos.py [--stage push]
"""

import argparse
import re
import sys
from pathlib import Path


def find_todos_in_proposals() -> list[tuple[Path, int, str]]:
    """Find all TODO comments in proposal markdown files.

    Returns list of (file_path, line_number, line_content) tuples.
    """
    proposals_dir = Path("proposals")
    if not proposals_dir.exists():
        return []

    todos: list[tuple[Path, int, str]] = []
    todo_pattern = re.compile(r"\bTODO\b", re.IGNORECASE)

    for md_file in proposals_dir.rglob("*.md"):
        # Skip review files
        if "_review_" in md_file.name or md_file.name.endswith("_review.md"):
            continue

        try:
            content = md_file.read_text()
            for i, line in enumerate(content.splitlines(), 1):
                if todo_pattern.search(line):
                    todos.append((md_file, i, line.strip()))
        except Exception:
            continue

    return todos


def main() -> int:
    parser = argparse.ArgumentParser(description="Check for TODOs in proposals")
    parser.add_argument(
        "--stage",
        choices=["commit", "push"],
        default="commit",
        help="Which stage is running (commit warns, push blocks)",
    )
    args = parser.parse_args()

    todos = find_todos_in_proposals()

    if not todos:
        return 0

    # Group by file
    by_file: dict[Path, list[tuple[int, str]]] = {}
    for file_path, line_num, line in todos:
        if file_path not in by_file:
            by_file[file_path] = []
        by_file[file_path].append((line_num, line))

    if args.stage == "push":
        print("\n" + "=" * 70)
        print("PUSH BLOCKED: TODOs exist in proposals")
        print("=" * 70)
        print("\nResolve these TODOs before pushing:\n")
    else:
        print("\n" + "-" * 70)
        print("⚠️  REMINDER: TODOs in proposals need attention")
        print("-" * 70 + "\n")

    for file_path, lines in by_file.items():
        print(f"  {file_path}:")
        for line_num, line in lines:
            # Truncate long lines
            display_line = line[:60] + "..." if len(line) > 60 else line
            print(f"    L{line_num}: {display_line}")
        print()

    if args.stage == "push":
        print("To unblock: Update the proposals to address/remove the TODOs.")
        print("=" * 70 + "\n")
        return 1
    else:
        # Warn but don't block commits
        print("These will block push until resolved.")
        print("-" * 70 + "\n")
        return 0


if __name__ == "__main__":
    sys.exit(main())
