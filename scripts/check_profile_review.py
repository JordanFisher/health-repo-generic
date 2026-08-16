#!/usr/bin/env python3
"""Check if PROFILE.md needs review when running notes are changed.

When running notes are modified, this hook reminds the user to review
the profile for potential updates (new medications, symptoms, etc.).

The profile has a "Last reviewed: YYYY-MM-DD" date at the bottom.
If running notes are staged and the profile hasn't been reviewed recently,
emit a warning (but don't block the commit).
"""

import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
PROFILE_PATH = REPO_ROOT / "PROFILE.md"
REVIEW_STALE_DAYS = 14  # Warn if profile not reviewed in this many days


def get_staged_files() -> list[str]:
    """Get list of staged files."""
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip().split("\n") if result.stdout.strip() else []


def has_running_notes_changes(staged_files: list[str]) -> bool:
    """Check if any running notes are staged."""
    return any(f.startswith("running-notes/") for f in staged_files)


def get_profile_last_reviewed() -> datetime | None:
    """Parse the last reviewed date from PROFILE.md."""
    if not PROFILE_PATH.exists():
        return None

    content = PROFILE_PATH.read_text()
    match = re.search(r"\*\*Last reviewed:\*\*\s+(\d{4}-\d{2}-\d{2})", content)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y-%m-%d")
        except ValueError:
            return None
    return None


def main() -> int:
    staged = get_staged_files()

    if not has_running_notes_changes(staged):
        return 0

    # Running notes are being changed - check profile review date
    last_reviewed = get_profile_last_reviewed()
    today = datetime.now()

    if last_reviewed is None:
        print("\n" + "=" * 60)
        print("PROFILE REVIEW REMINDER")
        print("=" * 60)
        print("Running notes are being changed, but PROFILE.md")
        print("has no 'Last reviewed' date.")
        print("")
        print("Consider adding:")
        print(f"  **Last reviewed:** {today.strftime('%Y-%m-%d')}")
        print("=" * 60 + "\n")
        return 0  # Warning only, don't block

    days_since_review = (today - last_reviewed).days

    if days_since_review > REVIEW_STALE_DAYS:
        print("\n" + "=" * 60)
        print("PROFILE REVIEW REMINDER")
        print("=" * 60)
        print("Running notes are being changed, but PROFILE.md")
        print(f"hasn't been reviewed in {days_since_review} days.")
        print("")
        print("Changes being committed may include:")
        for f in staged:
            if f.startswith("running-notes/"):
                print(f"  - {f}")
        print("")
        print("If the profile needs updating (new meds, symptoms, labs):")
        print("  1. Edit PROFILE.md")
        print(f"  2. Update 'Last reviewed' to {today.strftime('%Y-%m-%d')}")
        print("")
        print("If no changes needed, just update the date to confirm review.")
        print("=" * 60 + "\n")

    return 0  # Always pass - this is just a reminder


if __name__ == "__main__":
    sys.exit(main())
