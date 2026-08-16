#!/usr/bin/env python3
"""Pre-commit hook to ensure proposal changes are tracked.

When proposal.md has significant changes (>50 lines diff), this hook
requires that at least one tracking file also be modified:
- HUMAN.md (for human decisions)
- scratchpad.md (for working notes and small changes)
- QUESTIONS.md (for decision status updates)

This prevents decisions from getting lost and ensures reviewers see
the latest context.

Usage:
    uv run python scripts/check_decision_tracking.py [files...]

Exit codes:
    0: Decision tracking is adequate
    1: Missing decision tracking (commit blocked)
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent

# Files that count as "decision tracking"
TRACKING_FILES = {"HUMAN.md", "scratchpad.md", "QUESTIONS.md"}

# Minimum line diff to trigger the check (0 = all changes require tracking)
MIN_DIFF_LINES = 0


def get_staged_files() -> list[Path]:
    """Get list of files staged for commit."""
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )
    if result.returncode != 0:
        return []

    files = []
    for line in result.stdout.strip().split("\n"):
        if line:
            files.append(REPO_ROOT / line)
    return files


def get_diff_line_count(file_path: Path) -> int:
    """Get the number of changed lines for a staged file."""
    result = subprocess.run(
        ["git", "diff", "--cached", "--numstat", str(file_path)],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )
    if result.returncode != 0 or not result.stdout.strip():
        return 0

    # Format: "added\tremoved\tfilename"
    parts = result.stdout.strip().split("\t")
    if len(parts) >= 2:
        try:
            added = int(parts[0]) if parts[0] != "-" else 0
            removed = int(parts[1]) if parts[1] != "-" else 0
            return added + removed
        except ValueError:
            return 0
    return 0


def find_proposal_dirs_with_changes(files: list[Path]) -> dict[Path, int]:
    """Find proposal directories with changed proposal.md files.

    Returns dict of {proposal_dir: diff_line_count}
    """
    proposals = {}

    for f in files:
        if f.name == "proposal.md" and "proposals/" in str(f):
            proposal_dir = f.parent
            diff_lines = get_diff_line_count(f)
            proposals[proposal_dir] = diff_lines

    return proposals


def has_tracking_file_changed(proposal_dir: Path, staged_files: list[Path]) -> bool:
    """Check if any tracking file in the proposal dir was also changed."""
    for tracking_file in TRACKING_FILES:
        tracking_path = proposal_dir / tracking_file
        if tracking_path in staged_files:
            return True
    return False


def main():
    # Get proposal.md files from args (pre-commit passes matching files)
    if len(sys.argv) > 1:
        proposal_files = [REPO_ROOT / f for f in sys.argv[1:]]
    else:
        proposal_files = get_staged_files()

    if not proposal_files:
        return 0

    # Find proposals with significant changes
    proposals = find_proposal_dirs_with_changes(proposal_files)

    if not proposals:
        return 0

    # Get ALL staged files to check for tracking files
    all_staged = get_staged_files()

    # Check each proposal for tracking
    missing_tracking = []
    for proposal_dir, diff_lines in proposals.items():
        if not has_tracking_file_changed(proposal_dir, all_staged):
            missing_tracking.append((proposal_dir, diff_lines))

    if not missing_tracking:
        return 0

    # Report missing tracking
    print("\n" + "=" * 70)
    print("COMMIT BLOCKED: Proposal changes require decision tracking")
    print("=" * 70)
    print("\nThe following proposals were modified but no tracking file was updated:\n")

    for proposal_dir, diff_lines in missing_tracking:
        try:
            rel_path = proposal_dir.relative_to(REPO_ROOT)
        except ValueError:
            rel_path = proposal_dir
        print(f"  - {rel_path}/proposal.md ({diff_lines} lines changed)")

    print("\n" + "-" * 70)
    print("HOW TO FIX:")
    print("-" * 70)
    print("""
Update one of these files in the proposal directory:

  HUMAN.md      - For human decisions made or changed
                  Example: "## Decision X (YYYY-MM-DD)
                           Decided to use approach A because..."

  QUESTIONS.md  - For decision status updates
                  Example: Mark a question as RESOLVED

  scratchpad.md - For changes you've made to the proposal or working notes
                  Add to the "## Changes" section at the bottom:
                  "- YYYY-MM-DD: Fixed typos in dosing section"

NOTE: If a human made a decision during this session, it MUST go in HUMAN.md - not just scratchpad.md. Future sessions need to see what was decided and why. If a prior decisions is being changed by the human, be sure to update that as well.

Even for small changes, add a line to scratchpad.md's "## Changes" section so there's an audit trail of what changed and when.

The reason this is important is because a new comer (reviewers, humans, future you) needs to understand the current state of decisions without digging through diffs. We also need to ensure other documents aren't stale if decisions have changed.
""")

    print("-" * 70)
    print("IMPORTANT - PROPAGATE CHANGES:")
    print("-" * 70)
    print("""
If this change affects other documents, UPDATE THEM NOW:

  - Parent proposals (check if assumptions changed)
  - Child/sibling proposals (check if they reference stale info)
  - CLAUDE.md key insights (if architectural decisions changed)

You might need to grep or do local searches to find all semantically affected files.

Stale cross-references cause reviewers to flag issues that were
already resolved. Better to update everything in one commit.
""")
    print("=" * 70 + "\n")

    return 1


if __name__ == "__main__":
    sys.exit(main())
