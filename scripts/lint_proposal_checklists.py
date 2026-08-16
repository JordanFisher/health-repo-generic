#!/usr/bin/env python3
"""Pre-commit hook to detect unfinished proposal checklist items.

Scans proposal directories for CHECKLIST.md files and reports
unchecked items as suggested todos for the agent.
"""

import re
import sys
from pathlib import Path


def find_unchecked_items(filepath: Path) -> list[tuple[str, str]]:
    """Find all unchecked checkbox items in a markdown file.

    Returns list of (proposal_name, item_text) tuples.
    """
    content = filepath.read_text()
    proposal_dir = filepath.parent.name

    # Match unchecked boxes: - [ ] text
    pattern = r"^- \[ \] \*\*(.+?)\*\*"
    matches = re.findall(pattern, content, re.MULTILINE)

    return [(proposal_dir, item) for item in matches]


def main() -> int:
    """Main entry point."""
    proposals_dir = Path("proposals")

    if not proposals_dir.exists():
        return 0

    all_unchecked: list[tuple[str, str]] = []

    for checklist in proposals_dir.glob("*/CHECKLIST.md"):
        unchecked = find_unchecked_items(checklist)
        all_unchecked.extend(unchecked)

    if all_unchecked:
        print("\n" + "=" * 60)
        print("📋 PROPOSAL CHECKLIST ITEMS (suggested todos)")
        print("=" * 60)

        # Group by proposal
        by_proposal: dict[str, list[str]] = {}
        for proposal, item in all_unchecked:
            if proposal not in by_proposal:
                by_proposal[proposal] = []
            by_proposal[proposal].append(item)

        for proposal, items in sorted(by_proposal.items()):
            print(f"\n📁 {proposal}:")
            for item in items:
                print(f"   - [ ] {item}")

        print("\n" + "=" * 60)
        print("Run these checklist items to complete proposal reviews.")
        print("=" * 60 + "\n")

        # Don't fail the commit, just inform
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
