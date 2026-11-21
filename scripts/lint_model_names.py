#!/usr/bin/env python3
"""
Pre-commit hook to detect hardcoded model names in code.

Model names should come from lib/api_config.py, not be hardcoded.
This prevents version drift and makes updates easier.

Usage:
    uv run python scripts/lint_model_names.py [files...]

Exit codes:
    0 - No violations found
    1 - Hardcoded model names detected
"""

import re
import sys
from pathlib import Path

# Patterns that indicate hardcoded model names
MODEL_PATTERNS = [
    # Gemini models (gemini-1.5-pro, gemini-2.5-flash, gemini-3-pro, etc.)
    r'["\']gemini-\d+(?:\.\d+)?-(?:pro|flash|ultra)(?:-preview)?["\']',
    # Claude models (claude-3-opus, claude-sonnet-4, etc.)
    r'["\']claude-(?:opus|sonnet|haiku)-\d+(?:\.\d+)?(?:-\d+)?["\']',
    r'["\']claude-\d+-(?:opus|sonnet|haiku)(?:-\d+)?["\']',
    # GPT models (gpt-4, gpt-4o, gpt-4-turbo, gpt-5.2-pro, etc.)
    r'["\']gpt-\d+(?:\.\d+)?(?:-(?:pro|turbo|mini))?(?:-\d+)?["\']',
    r'["\']gpt-\d+o(?:-\d+)?["\']',  # gpt-4o style
    # Codename-style ids (gemini-4-carbon, gemini-3-pro-image, gpt-6.2-astra, gpt-5.6-sol)
    r'["\']gemini-\d+(?:\.\d+)?-[a-z]+(?:-[a-z]+)*["\']',
    r'["\']gpt-\d+(?:\.\d+)?-[a-z]+["\']',
]

# Files/directories to exclude from checking
EXCLUDE_PATTERNS = [
    r"api_config\.py$",  # The config file itself defines model names
    r"\.meta\.yaml$",  # Metadata files that record which model was used
    r"_review.*\.md$",  # Review files record which model reviewed them
    r"/reviews/",  # Review directories
    r"__pycache__",
    r"\.git/",
    r"\.venv/",
]

# Directories to check
CHECK_DIRS = ["lib", "scripts", "skills"]


def should_check_file(filepath: Path) -> bool:
    """Determine if a file should be checked."""
    path_str = str(filepath)

    # Only check .py and .md files in code directories
    if filepath.suffix not in [".py", ".md"]:
        return False

    # Check exclusion patterns
    for pattern in EXCLUDE_PATTERNS:
        if re.search(pattern, path_str):
            return False

    return True


def check_file(filepath: Path) -> list[tuple[int, str, str]]:
    """
    Check a file for hardcoded model names.

    Returns list of (line_number, line_content, matched_pattern) tuples.
    """
    violations = []

    try:
        content = filepath.read_text()
    except Exception:
        return violations

    lines = content.split("\n")

    for i, line in enumerate(lines, 1):
        # Skip comment lines that are documentation/examples
        stripped = line.strip()
        if stripped.startswith("#") and "example" in stripped.lower():
            continue

        for pattern in MODEL_PATTERNS:
            if re.search(pattern, line):
                violations.append((i, line.strip(), pattern))
                break  # Only report once per line

    return violations


def main(files: list[str] | None = None) -> int:
    """
    Main entry point.

    Args:
        files: List of files to check. If None, checks all relevant files.

    Returns:
        Exit code (0 = success, 1 = violations found)
    """
    repo_root = Path(__file__).parent.parent

    if files:
        # Check specific files (pre-commit mode)
        files_to_check = [Path(f) for f in files if should_check_file(Path(f))]
    else:
        # Check all files in target directories
        files_to_check = []
        for dir_name in CHECK_DIRS:
            dir_path = repo_root / dir_name
            if dir_path.exists():
                for pattern in ["**/*.py", "**/*.md"]:
                    for filepath in dir_path.glob(pattern):
                        if should_check_file(filepath):
                            files_to_check.append(filepath)

    all_violations = []

    for filepath in files_to_check:
        violations = check_file(filepath)
        if violations:
            all_violations.append((filepath, violations))

    if all_violations:
        print("ERROR: Hardcoded model names detected!")
        print("Use lib/api_config.py to get model names instead.")
        print()
        for filepath, violations in all_violations:
            print(f"{filepath}:")
            for line_num, line_content, _ in violations:
                print(f"  Line {line_num}: {line_content}")
            print()
        print("Fix: Use get_model_config() from lib/api_config.py")
        print('  Example: model = get_model_config("critic").model')
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] if len(sys.argv) > 1 else None))
