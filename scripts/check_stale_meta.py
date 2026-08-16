#!/usr/bin/env python3
"""Pre-commit hook to check for stale document metadata.

This script checks if any staged files have associated .meta.yaml files
with stale content hashes. If so, it blocks the commit and instructs the
user (or agent) to update the metadata.

Usage:
    uv run python scripts/check_stale_meta.py [files...]

If no files are provided, checks all staged files.

Exit codes:
    0: All metadata is up to date
    1: Some metadata is stale (commit blocked)
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.document_utils import is_meta_stale, meta_path_for

REPO_ROOT = Path(__file__).parent.parent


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


def find_documents_with_meta(files: list[Path]) -> list[Path]:
    """
    Find documents that have associated .meta.yaml files.

    Checks both:
    1. Direct matches (file.md has file.meta.yaml)
    2. Associated documents (if file.meta.yaml is staged, check file.md)
    """
    documents = []

    for f in files:
        # Skip non-existent files
        if not f.exists():
            continue

        # If this is a document with a meta file
        if f.suffix == ".md":
            meta_file = meta_path_for(f)
            if meta_file.exists():
                documents.append(f)

        # If this is a meta file, check its document
        elif f.suffix == ".yaml" and f.stem.endswith(".meta"):
            # .meta.yaml -> .md (e.g., proposal.meta.yaml -> proposal.md)
            stem = f.stem  # "proposal.meta"
            if stem.endswith(".meta"):
                stem = stem[:-5]  # "proposal"
            doc_path = f.parent / f"{stem}.md"
            if doc_path.exists() and doc_path not in documents:
                documents.append(doc_path)

    return documents


def main():
    # Get files to check
    if len(sys.argv) > 1:
        files = [Path(f) for f in sys.argv[1:]]
    else:
        files = get_staged_files()

    if not files:
        return 0

    # Find documents with metadata
    documents = find_documents_with_meta(files)

    if not documents:
        return 0

    # Check for stale metadata
    stale = []
    for doc_path in documents:
        if is_meta_stale(doc_path):
            stale.append(doc_path)

    if not stale:
        return 0

    # Report stale metadata
    print("\n" + "=" * 70)
    print("COMMIT BLOCKED: Stale document metadata detected")
    print("=" * 70)
    print("\nThe following documents have been modified but their metadata")
    print("(.meta.yaml) has not been updated:\n")

    for doc_path in stale:
        try:
            rel_path = doc_path.relative_to(REPO_ROOT)
        except ValueError:
            rel_path = doc_path
        print(f"  • {rel_path}")

    print("\n" + "-" * 70)
    print("HOW TO FIX:")
    print("-" * 70)
    print("\nUpdate the metadata using the update-meta subagent or script:\n")
    print("  # Update a single file:")
    try:
        example_path = stale[0].relative_to(REPO_ROOT)
    except ValueError:
        example_path = stale[0]
    print(f"  uv run python scripts/update_meta.py {example_path}")
    print("\n  # Update all stale metadata:")
    print("  uv run python scripts/update_meta.py --all")
    print("\n  # Or use the update-meta subagent")
    print("\n" + "-" * 70)
    print("WHY THIS MATTERS:")
    print("-" * 70)
    print("""
Metadata files (.meta.yaml) contain summaries and search terms used by
the local-search subagent to find relevant documents. When a document
changes, its metadata must be updated to reflect new content, insights,
and conclusions.

The summary should:
  • Match the document's Summary/TLDR section directly
  • Include ALL key insights and conclusions
  • Be terse - every word should add value

The search_index should include:
  • Document title and key topics
  • Technical terms and jargon
  • Referenced IDs (goals, proposals, etc.)
  • Key conclusions as searchable phrases
""")
    print("=" * 70 + "\n")

    return 1


if __name__ == "__main__":
    sys.exit(main())
