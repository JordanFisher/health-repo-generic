#!/usr/bin/env python3
"""Update metadata for a document using LLM-based extraction.

This script reads a document (proposal, brainstorm, etc.) and uses an LLM to:
1. Extract/update the summary (should match the doc's Summary/TLDR section)
2. Generate relevant search index terms
3. Update the content hash to mark metadata as current

Usage:
    uv run python scripts/update_meta.py <document_path>
    uv run python scripts/update_meta.py proposals/2511-xyz/proposal.md
    uv run python scripts/update_meta.py --check <document_path>  # Just check if stale
    uv run python scripts/update_meta.py --all  # Update all stale metadata

The summary should be a direct extraction of the document's Summary/TLDR section,
capturing all key insights and conclusions while remaining terse. Search index
terms should include relevant technical terms, concepts, and phrases that would
help an LLM find this document when searching.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


from lib.document_utils import (
    is_meta_stale,
    load_meta_yaml,
    meta_path_for,
    save_meta_yaml,
)

REPO_ROOT = Path(__file__).parent.parent

# Maximum content length to send to LLM (avoid token limits)
MAX_CONTENT_LENGTH = 50000


def extract_metadata_with_llm(content: str, doc_path: Path) -> dict:
    """
    Use LLM to extract summary and search index from document content.

    Args:
        content: Document content (markdown)
        doc_path: Path to document (for context)

    Returns:
        Dict with 'summary' and 'search_index' keys
    """
    import anthropic

    from lib.api_config import get_model_config

    # Truncate if too long
    if len(content) > MAX_CONTENT_LENGTH:
        content = content[:MAX_CONTENT_LENGTH] + "\n\n[... content truncated ...]"

    prompt = f"""Analyze this document and extract metadata for search indexing.

## Document Path
{doc_path}

## Document Content
{content}

## Your Task

Extract two pieces of metadata:

### 1. Summary
Create a terse summary that captures ALL key insights and conclusions from the document.
- If the document has a "Summary" or "TLDR" section, use that content directly (don't paraphrase)
- Include specific numbers, conclusions, and key findings
- Keep it to 2-8 sentences maximum
- Be dense with information - every word should add value
- But make sure you get the most important relevant context. Other work may depend on this summary.
- If there are design decisions that could impact other work, include those too.

### 2. Search Index
Generate 5-15 search phrases that would help find this document:
- Include the document title/topic
- Include key technical terms and concepts
- Include any IDs referenced (goal IDs, proposal IDs, etc.)
- Include domain-specific jargon
- Include related concepts someone might search for
- Include any conclusions or findings as searchable phrases

## Response Format
Respond with ONLY valid JSON in this exact format:
{{
  "summary": "Your terse summary here with all key insights and conclusions.",
  "search_index": [
    "phrase 1",
    "phrase 2",
    "phrase 3"
  ]
}}

Your response (JSON only):"""

    model_config = get_model_config("primary")
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=model_config.model,
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.content[0].text

    # Extract JSON from response
    match = re.search(r"\{.*\}", response_text, re.DOTALL)
    if match:
        response_text = match.group(0)

    try:
        result = json.loads(response_text)
        return {
            "summary": result.get("summary", ""),
            "search_index": result.get("search_index", []),
        }
    except json.JSONDecodeError as e:
        print(f"Warning: Could not parse LLM response: {e}", file=sys.stderr)
        print(f"Response was: {response_text[:500]}", file=sys.stderr)
        return {"summary": "", "search_index": []}


def update_document_meta(doc_path: Path, dry_run: bool = False) -> bool:
    """
    Update metadata for a single document.

    Args:
        doc_path: Path to the document
        dry_run: If True, print what would be updated without saving

    Returns:
        True if metadata was updated (or would be in dry_run), False otherwise
    """
    doc_path = Path(doc_path).resolve()
    meta_file = meta_path_for(doc_path)

    if not doc_path.exists():
        print(f"Error: Document not found: {doc_path}", file=sys.stderr)
        return False

    if not meta_file.exists():
        print(f"Error: No metadata file for: {doc_path}", file=sys.stderr)
        print(f"  Expected: {meta_file}", file=sys.stderr)
        return False

    # Load typed metadata (will raise ValueError if schema is invalid)
    try:
        metadata = load_meta_yaml(doc_path)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return False

    if metadata is None:
        print(f"Error: Could not load metadata: {meta_file}", file=sys.stderr)
        return False

    # Read document content
    content = doc_path.read_text()

    # Extract new metadata using LLM
    print(f"Extracting metadata for: {doc_path.relative_to(REPO_ROOT)}")
    extracted = extract_metadata_with_llm(content, doc_path.relative_to(REPO_ROOT))

    if not extracted["summary"]:
        print("Warning: LLM did not return a summary", file=sys.stderr)
        return False

    # Show what will be updated
    old_summary = metadata.summary
    old_search_index = metadata.search_index
    new_summary = extracted["summary"]
    new_search_index = extracted["search_index"]

    print(
        f"\n  Old summary: {old_summary[:100]}..."
        if len(old_summary) > 100
        else f"\n  Old summary: {old_summary}"
    )
    print(
        f"  New summary: {new_summary[:100]}..."
        if len(new_summary) > 100
        else f"  New summary: {new_summary}"
    )
    print(f"  Old search terms: {len(old_search_index)} terms")
    print(f"  New search terms: {len(new_search_index)} terms")

    if dry_run:
        print("  [DRY RUN] Would update metadata")
        return True

    # Update typed metadata
    metadata.summary = new_summary
    metadata.search_index = new_search_index
    save_meta_yaml(doc_path, metadata, update_hash=True)

    print(f"  Updated: {meta_file.relative_to(REPO_ROOT)}")
    return True


def find_all_meta_files() -> list[tuple[Path, Path]]:
    """
    Find all document/metadata pairs in the repository.

    Returns:
        List of (document_path, meta_path) tuples
    """
    pairs = []

    for meta_file in REPO_ROOT.rglob("*.meta.yaml"):
        # Skip reviews - they're metadata about reviews, not documents
        if "/reviews/" in str(meta_file):
            continue

        # Determine the document path
        # Handle .meta.yaml -> .md (e.g., proposal.meta.yaml -> proposal.md)
        stem = meta_file.stem  # "proposal.meta"
        if stem.endswith(".meta"):
            stem = stem[:-5]  # "proposal"
        doc_path = meta_file.parent / f"{stem}.md"

        if doc_path.exists():
            pairs.append((doc_path, meta_file))

    return pairs


def check_stale_metadata() -> list[Path]:
    """
    Find all documents with stale metadata.

    Returns:
        List of document paths with stale metadata
    """
    stale = []
    for doc_path, _meta_path in find_all_meta_files():
        if is_meta_stale(doc_path):
            stale.append(doc_path)
    return stale


def main():
    parser = argparse.ArgumentParser(description="Update document metadata using LLM extraction")
    parser.add_argument(
        "document",
        type=Path,
        nargs="?",
        help="Path to the document to update",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Just check if metadata is stale, don't update",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Update all stale metadata files",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be updated without saving",
    )
    parser.add_argument(
        "--list-stale",
        action="store_true",
        help="List all documents with stale metadata",
    )

    args = parser.parse_args()

    # List stale mode
    if args.list_stale:
        stale = check_stale_metadata()
        if stale:
            print(f"Found {len(stale)} documents with stale metadata:\n")
            for doc_path in stale:
                print(f"  {doc_path.relative_to(REPO_ROOT)}")
        else:
            print("All metadata is up to date.")
        return 0

    # Check mode for single document
    if args.check and args.document:
        doc_path = args.document.resolve()
        if is_meta_stale(doc_path):
            print(f"STALE: {doc_path.relative_to(REPO_ROOT)}")
            return 1
        else:
            print(f"OK: {doc_path.relative_to(REPO_ROOT)}")
            return 0

    # Update all stale mode
    if args.all:
        stale = check_stale_metadata()
        if not stale:
            print("All metadata is up to date.")
            return 0

        print(f"Found {len(stale)} documents with stale metadata:\n")
        updated = 0
        for doc_path in stale:
            if update_document_meta(doc_path, dry_run=args.dry_run):
                updated += 1
            print()

        print(f"\nUpdated {updated}/{len(stale)} documents")
        return 0

    # Single document mode
    if args.document:
        success = update_document_meta(args.document, dry_run=args.dry_run)
        return 0 if success else 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
