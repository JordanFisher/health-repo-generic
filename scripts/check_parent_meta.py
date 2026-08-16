#!/usr/bin/env python3
"""Pre-commit hook to check if parent proposal metadata needs updating.

When a sub-proposal is modified, this hook checks if the parent proposal's
metadata should also be updated to reflect child changes.

Usage:
    uv run python scripts/check_parent_meta.py [files...]

The hook will:
1. Find any proposal files in the staged changes
2. Look up parent_proposal_id from EITHER:
   - The proposal's .meta.yaml file (preferred)
   - The active.yaml registry (fallback)
3. If a child was modified, BLOCK if the parent wasn't also touched

To unblock:
- Add a TODO comment to the parent proposal noting the child change
- Or update the parent's metadata
- Or make any edit to the parent (even whitespace) and stage it
"""

import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent


def load_proposals() -> list[dict]:
    """Load all proposals from active.yaml."""
    proposals_path = REPO_ROOT / "agent-state" / "proposals" / "active.yaml"
    if not proposals_path.exists():
        return []

    with open(proposals_path) as f:
        return yaml.safe_load(f) or []


def load_meta_yaml(proposal_path: Path) -> dict | None:
    """Load the .meta.yaml file for a proposal."""
    meta_path = proposal_path.with_suffix(".meta.yaml")
    if not meta_path.exists():
        # Try absolute path
        abs_meta_path = REPO_ROOT / meta_path
        if not abs_meta_path.exists():
            return None
        meta_path = abs_meta_path

    try:
        with open(meta_path) as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return None


def load_front_matter(proposal_path: Path) -> dict | None:
    """Load front matter (YAML) from a proposal.md file."""
    if not proposal_path.exists():
        abs_path = REPO_ROOT / proposal_path
        if not abs_path.exists():
            return None
        proposal_path = abs_path

    try:
        with open(proposal_path) as f:
            content = f.read()
        # Check for YAML front matter
        if content.startswith("---"):
            # Find the closing ---
            end_idx = content.find("---", 3)
            if end_idx > 0:
                front_matter = content[3:end_idx].strip()
                return yaml.safe_load(front_matter) or {}
    except Exception:
        return None
    return None


def get_parent_id_from_document(proposal_path: Path) -> str | None:
    """Get parent_proposal_id from either front matter or .meta.yaml file.

    Checks front matter first, then .meta.yaml file.
    """
    # First try front matter in proposal.md
    front_matter = load_front_matter(proposal_path)
    if front_matter and front_matter.get("parent_proposal_id"):
        return front_matter.get("parent_proposal_id")

    # Fall back to .meta.yaml file
    meta = load_meta_yaml(proposal_path)
    if meta:
        return meta.get("parent_proposal_id")
    return None


def get_proposal_by_document_path(proposals: list[dict], doc_path: str) -> dict | None:
    """Find a proposal by its document_path."""
    doc_path_normalized = str(Path(doc_path))
    for p in proposals:
        p_path = str(Path(p.get("document_path", "")))
        if p_path == doc_path_normalized:
            return p
    return None


def get_proposal_by_id(proposals: list[dict], proposal_id: str) -> dict | None:
    """Find a proposal by its ID."""
    for p in proposals:
        if p.get("id") == proposal_id:
            return p
    return None


def find_parent_doc_path(parent_id: str, proposals: list[dict]) -> str | None:
    """Find parent proposal's document path by ID.

    First checks active.yaml, then searches the proposals directory.
    """
    # Try active.yaml first
    parent = get_proposal_by_id(proposals, parent_id)
    if parent:
        return parent.get("document_path")

    # Fall back to searching proposals directory
    proposals_dir = REPO_ROOT / "proposals"
    for proposal_dir in proposals_dir.iterdir():
        if proposal_dir.is_dir() and parent_id in proposal_dir.name:
            proposal_file = proposal_dir / "proposal.md"
            if proposal_file.exists():
                return str(proposal_file.relative_to(REPO_ROOT))

    return None


def get_all_staged_files() -> list[Path]:
    """Get all files staged for commit using git."""
    import subprocess

    try:
        result = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            capture_output=True,
            text=True,
            check=True,
            cwd=REPO_ROOT,
        )
        return [Path(f) for f in result.stdout.strip().split("\n") if f]
    except subprocess.CalledProcessError:
        return []


def main():
    # Get list of files from arguments (passed by pre-commit)
    # NOTE: pre-commit may batch files, so we also query git directly
    changed_files = [Path(f) for f in sys.argv[1:] if f]

    # Get ALL staged files from git (important: pre-commit batches files)
    all_staged_files = get_all_staged_files()

    if not changed_files:
        return 0

    # Filter for proposal files only
    proposal_files = []
    for f in changed_files:
        # Check if it's a proposal.md file
        if f.name == "proposal.md" and "proposals/" in str(f):
            proposal_files.append(f)
        # Also check meta files
        elif f.name == "proposal.meta.yaml" and "proposals/" in str(f):
            # Convert to proposal.md path
            proposal_files.append(f.parent / "proposal.md")

    if not proposal_files:
        return 0

    # Load proposals from active.yaml (for fallback and parent lookup)
    proposals = load_proposals()

    # Track which parent proposals need attention
    parents_needing_attention = {}

    for proposal_file in proposal_files:
        # Get relative path
        try:
            rel_path = proposal_file.relative_to(REPO_ROOT)
        except ValueError:
            rel_path = proposal_file

        # First, try to get parent_proposal_id from front matter or .meta.yaml file
        parent_id = get_parent_id_from_document(REPO_ROOT / rel_path)

        # Fall back to active.yaml if not found in meta
        if not parent_id:
            proposal = get_proposal_by_document_path(proposals, str(rel_path))
            if proposal:
                parent_id = proposal.get("parent_proposal_id")

        if not parent_id:
            continue  # Top-level proposal, no parent to check

        # Find parent proposal's document path
        parent_doc_path = find_parent_doc_path(parent_id, proposals)
        if not parent_doc_path:
            continue

        # Get parent title from active.yaml if available
        parent = get_proposal_by_id(proposals, parent_id)
        parent_title = parent.get("title") if parent else f"Proposal {parent_id}"

        # Get child title from active.yaml or meta.yaml
        child_proposal = get_proposal_by_document_path(proposals, str(rel_path))
        if child_proposal:
            child_title = child_proposal.get("title")
        else:
            # Try to get from meta.yaml
            child_meta = load_meta_yaml(REPO_ROOT / rel_path)
            child_title = rel_path.parent.name if not child_meta else str(rel_path)

        # Check if parent's proposal.md or meta.yaml is also in the changeset
        # Use ALL staged files, not just the batched files from pre-commit
        parent_path = Path(parent_doc_path)
        parent_meta_path = parent_path.with_suffix(".meta.yaml")

        parent_files_in_commit = [
            f
            for f in all_staged_files
            if str(f).endswith(str(parent_path)) or str(f).endswith(str(parent_meta_path))
        ]

        if not parent_files_in_commit:
            parents_needing_attention[parent_id] = {
                "parent_title": parent_title,
                "parent_path": parent_doc_path,
                "child_title": child_title,
                "child_path": str(rel_path),
            }

    if parents_needing_attention:
        print("\n" + "=" * 70)
        print("COMMIT BLOCKED: Parent proposal needs acknowledgment")
        print("=" * 70)
        print("\nThe following child proposals were modified, but their")
        print("parent proposals weren't touched:\n")

        for parent_id, info in parents_needing_attention.items():
            print(f"  Child:  {info['child_title']}")
            print(f"          {info['child_path']}")
            print(f"  Parent: {info['parent_title']} ({parent_id})")
            print(f"          {info['parent_path']}")
            print()

        print("-" * 70)
        print("HOW TO UNBLOCK:")
        print("-" * 70)
        print()
        print("Add a TODO to the parent proposal acknowledging the change:")
        print()
        print("  In the parent's Open Questions or TODO section, add:")
        print("  <!-- TODO: Review changes from <child-name> -->")
        print()
        print("  Then stage the parent file.")
        print()
        print("NOTE: TODOs will appear as reminders on every commit,")
        print("      and will BLOCK push until resolved.")
        print()
        print("-" * 70)
        print("WHY THIS MATTERS:")
        print("-" * 70)
        print()
        print("Parent proposals reference or summarize child proposals.")
        print("When a child changes, the parent should be reviewed to ensure")
        print("consistency. The TODO ensures you won't forget to follow up.")
        print()
        print("=" * 70)
        return 1  # Block the commit

    return 0


if __name__ == "__main__":
    sys.exit(main())
