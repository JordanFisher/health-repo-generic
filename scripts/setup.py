#!/usr/bin/env python3
"""Setup script for health-repo development environment.

Run after cloning:
    uv sync --all-extras
    uv run python scripts/setup.py
"""

import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    """Run a command and print it."""
    print(f"  $ {' '.join(cmd)}")
    return subprocess.run(cmd, check=check, cwd=REPO_ROOT)


def main() -> None:
    print("Setting up health-repo development environment...\n")

    # 1. Install pre-commit hooks (both pre-commit and pre-push)
    print("1. Installing pre-commit hooks...")
    run(["uv", "run", "pre-commit", "install", "--install-hooks"])
    run(["uv", "run", "pre-commit", "install", "--install-hooks", "-t", "pre-push"])

    # 2. Install custom hooks (post-commit for auto mode)
    print("\n2. Installing custom git hooks...")
    hooks_src = REPO_ROOT / "scripts" / "hooks"
    hooks_dst = REPO_ROOT / ".git" / "hooks"

    for hook_file in hooks_src.glob("*"):
        if hook_file.is_file() and hook_file.name != "pre-commit":
            # Don't overwrite pre-commit (managed by pre-commit framework)
            dst = hooks_dst / hook_file.name
            shutil.copy2(hook_file, dst)
            dst.chmod(0o755)
            print(f"  Installed {hook_file.name}")

    # 3. Generate CLAUDE.md
    print("\n3. Generating CLAUDE.md...")
    run(["uv", "run", "python", "scripts/synthesize_agent.py"])

    print("\n✓ Setup complete!")
    print("\nNext steps:")
    print("  - Read CLAUDE.md for system overview")
    print("  - Check agent-state/goals/ for current goals")
    print("  - Run `uv run pytest` to verify everything works")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print(f"\nError: Command failed with exit code {e.returncode}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(1)
