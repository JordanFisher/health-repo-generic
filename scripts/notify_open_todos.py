#!/usr/bin/env python3
"""
Post-commit hook script to notify about open todos in checklists.

When files are committed, this checks if any modified files have a CHECKLIST.md
in the same directory with open todos, and outputs a reminder.
"""

import re
import subprocess
import sys
from pathlib import Path


def get_committed_files() -> list[str]:
    """Get list of files changed in the last commit."""
    result = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return []
    return [f.strip() for f in result.stdout.strip().split("\n") if f.strip()]


def find_checklists_for_files(files: list[str]) -> set[Path]:
    """Find unique CHECKLIST.md files in directories containing modified files."""
    checklists = set()
    for file_path in files:
        path = Path(file_path)
        # Check the file's directory and parent directories up to proposals/
        current = path.parent
        while current.name and current != Path("."):
            checklist = current / "CHECKLIST.md"
            if checklist.exists():
                checklists.add(checklist)
                break
            # Stop at proposals/ or brainstorms/ level
            if current.parent.name in ("proposals", "brainstorms"):
                break
            current = current.parent
    return checklists


def count_open_todos(checklist_path: Path) -> tuple[int, int, list[str]]:
    """
    Count open and completed todos in a checklist.

    Returns: (open_count, completed_count, list of open todo descriptions)
    """
    content = checklist_path.read_text()

    # Match checkbox patterns: - [ ] or - [x] or - [X] or - [N/A]
    open_pattern = r"^- \[ \] \*\*([^*]+)\*\*"
    completed_pattern = r"^- \[[xX]\] \*\*([^*]+)\*\*"
    na_pattern = r"^- \[N/A\] \*\*([^*]+)\*\*"

    open_todos = []
    open_count = 0
    completed_count = 0

    for line in content.split("\n"):
        line = line.strip()
        if re.match(open_pattern, line):
            open_count += 1
            match = re.match(open_pattern, line)
            if match:
                open_todos.append(match.group(1).strip())
        elif re.match(completed_pattern, line):
            completed_count += 1
        elif re.match(na_pattern, line):
            completed_count += 1  # Count N/A as "done"

    return open_count, completed_count, open_todos


def get_current_stage(checklist_path: Path) -> str | None:
    """Extract the current stage from the checklist."""
    content = checklist_path.read_text()
    match = re.search(r"\*\*Current stage:\*\*\s*(.+)", content)
    if match:
        return match.group(1).strip()
    return None


def main():
    files = get_committed_files()
    if not files:
        return 0

    checklists = find_checklists_for_files(files)
    if not checklists:
        return 0

    has_open_todos = False
    output_lines = []

    for checklist in sorted(checklists):
        open_count, completed_count, open_todos = count_open_todos(checklist)

        if open_count > 0:
            has_open_todos = True
            total = open_count + completed_count
            # Get the proposal/brainstorm name from directory
            name = checklist.parent.name
            stage = get_current_stage(checklist)

            output_lines.append(f"📋 {name}: {open_count}/{total} todos remaining")
            if stage:
                output_lines.append(f"   Stage: {stage}")

            # Show first few open todos
            for todo in open_todos[:3]:
                output_lines.append(f"   → {todo}")
            if len(open_todos) > 3:
                output_lines.append(f"   ... and {len(open_todos) - 3} more")

    if has_open_todos:
        print("")
        print("==========================================")
        print("📝 OPEN CHECKLIST ITEMS")
        print("==========================================")
        for line in output_lines:
            print(line)
        print("==========================================")
        print("")

    return 0


if __name__ == "__main__":
    sys.exit(main())
