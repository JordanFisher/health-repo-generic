"""Utilities for working with document metadata.

This module provides functions for creating, loading, and updating
.meta.yaml files that accompany documents in the repository.
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import yaml

from lib.entities.document_metadata import (
    DocProvenance,
    DocType,
    DocumentMetadata,
)


def meta_path_for(doc_path: Path | str) -> Path:
    """Get the .meta.yaml path for a document."""
    doc_path = Path(doc_path)
    # Handle both .md and other extensions
    return doc_path.with_suffix(".meta.yaml")


def compute_content_hash(doc_path: Path | str) -> str:
    """
    Compute SHA256 hash of a document's content.

    Args:
        doc_path: Path to the document

    Returns:
        SHA256 hex digest of the file content
    """
    doc_path = Path(doc_path)
    if not doc_path.exists():
        raise FileNotFoundError(f"Document not found: {doc_path}")

    content = doc_path.read_bytes()
    return hashlib.sha256(content).hexdigest()


def is_meta_stale(doc_path: Path | str) -> bool:
    """
    Check if a document's metadata is stale (content changed since last update).

    Args:
        doc_path: Path to the document

    Returns:
        True if metadata is stale or missing, False if up-to-date

    Raises:
        ValueError: If metadata exists but fails schema validation
    """
    doc_path = Path(doc_path)
    meta_file = meta_path_for(doc_path)

    if not meta_file.exists():
        return True  # No metadata = stale

    if not doc_path.exists():
        return False  # No document = can't be stale

    metadata = load_meta_yaml(doc_path)
    if metadata is None:
        return True  # Can't load = stale

    if metadata.content_hash is None:
        return True  # No hash = stale

    current_hash = compute_content_hash(doc_path)
    return metadata.content_hash != current_hash


def load_meta_yaml(doc_path: Path | str) -> DocumentMetadata | None:
    """
    Load metadata for a document.

    Args:
        doc_path: Path to the document (not the .meta.yaml file)

    Returns:
        DocumentMetadata if exists, None if file doesn't exist

    Raises:
        ValueError: If metadata file exists but fails schema validation.
            Run `uv run python scripts/migrate_meta.py --migrate` to fix.
    """
    meta_file = meta_path_for(doc_path)
    if not meta_file.exists():
        return None

    with open(meta_file) as f:
        data = yaml.safe_load(f)

    try:
        return DocumentMetadata(**data)
    except Exception as e:
        raise ValueError(
            f"Invalid metadata schema in {meta_file}. "
            f"Run `uv run python scripts/migrate_meta.py --migrate` to fix. "
            f"Error: {e}"
        ) from e


def save_meta_yaml(
    doc_path: Path | str,
    metadata: DocumentMetadata,
    update_hash: bool = True,
) -> Path:
    """
    Save metadata for a document.

    Args:
        doc_path: Path to the document (not the .meta.yaml file)
        metadata: The metadata to save
        update_hash: If True, compute and store content hash of the document

    Returns:
        Path to the saved .meta.yaml file
    """
    doc_path = Path(doc_path)
    meta_file = meta_path_for(doc_path)
    meta_file.parent.mkdir(parents=True, exist_ok=True)

    # Update timestamp
    metadata.touch()

    # Update content hash if requested and document exists
    if update_hash and doc_path.exists():
        metadata.content_hash = compute_content_hash(doc_path)

    # Convert to dict with JSON-compatible datetime serialization
    data = metadata.model_dump(mode="json")

    with open(meta_file, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)

    return meta_file


def create_meta_yaml(
    doc_path: Path | str,
    doc_type: DocType,
    provenance: DocProvenance,
    provenance_why: str,
    summary: str,
    search_index: list[str] | None = None,
    tags: list[str] | None = None,
    source_url: str | None = None,
    source_document: str | None = None,
    summary_short: str = "",
    claude_md: str = "none",
    sync_with: list[str] | None = None,
    bundles: dict[str, str] | None = None,
) -> DocumentMetadata:
    """
    Create and save metadata for a new document.

    Args:
        doc_path: Path to the document
        doc_type: Type of document
        provenance: How this document came to exist
        provenance_why: Why this document was created
        summary: LONG summary (key takeaways — see DocumentMetadata.summary)
        search_index: Phrases for LLM search matching
        tags: Categorization tags
        source_url: Original URL for external docs
        source_document: For critiques: path to source doc
        summary_short: SHORT one-line summary (enough to decide whether to open)
        claude_md: CLAUDE.md inclusion level: full | long | short | none
        sync_with: Paths coupled to this file (warn-only sync hook)

    Returns:
        The created DocumentMetadata
    """
    metadata = DocumentMetadata(
        doc_type=doc_type,
        provenance=provenance,
        provenance_why=provenance_why,
        summary=summary,
        search_index=search_index or [],
        tags=tags or [],
        source_url=source_url,
        source_document=source_document,
        summary_short=summary_short,
        claude_md=claude_md,
        sync_with=sync_with or [],
        bundles=bundles or {},
    )

    if source_url:
        metadata.downloaded_at = datetime.now(UTC)

    save_meta_yaml(doc_path, metadata)
    return metadata


def update_meta_yaml(
    doc_path: Path | str,
    summary: str | None = None,
    search_index: list[str] | None = None,
    tags: list[str] | None = None,
    add_reference: str | None = None,
    add_referenced_by: str | None = None,
    summary_short: str | None = None,
    claude_md: str | None = None,
    sync_with: list[str] | None = None,
    bundles: dict[str, str] | None = None,
) -> DocumentMetadata | None:
    """
    Update existing metadata for a document.

    Args:
        doc_path: Path to the document
        summary: New summary (replaces existing)
        search_index: New search index (replaces existing)
        tags: New tags (replaces existing)
        add_reference: Add a document path to references
        add_referenced_by: Add a document path to referenced_by
        summary_short: New one-line short summary (replaces existing)
        claude_md: New CLAUDE.md inclusion level (full | long | short | none)
        sync_with: New sync-coupling path list (replaces existing)

    Returns:
        Updated metadata, or None if no metadata exists
    """
    metadata = load_meta_yaml(doc_path)
    if metadata is None:
        return None

    if summary is not None:
        metadata.summary = summary
    if search_index is not None:
        metadata.search_index = search_index
    if tags is not None:
        metadata.tags = tags
    if summary_short is not None:
        metadata.summary_short = summary_short
    if claude_md is not None:
        metadata.claude_md = claude_md
    if sync_with is not None:
        metadata.sync_with = sync_with
    if bundles is not None:
        metadata.bundles = bundles
    if add_reference and add_reference not in metadata.references:
        metadata.references.append(add_reference)
    if add_referenced_by and add_referenced_by not in metadata.referenced_by:
        metadata.referenced_by.append(add_referenced_by)

    save_meta_yaml(doc_path, metadata)
    return metadata


def get_review_history(doc_path: Path | str) -> list[dict]:
    """
    Get the review history for a document.

    Args:
        doc_path: Path to the document

    Returns:
        List of review pass information
    """
    metadata = load_meta_yaml(doc_path)
    if metadata is None:
        return []

    return [
        {
            "pass_number": rp.pass_number,
            "reviewer": rp.reviewer.value,
            "model": rp.model,
            "timestamp": rp.timestamp.isoformat(),
            "result_file": rp.result_file,
            "verdict": rp.verdict.value if rp.verdict else None,
            "summary": rp.summary,
        }
        for rp in metadata.review_passes
    ]


def format_cross_reference(
    doc_path: str,
    description: str,
    section: str | None = None,
    line_number: int | None = None,
) -> str:
    """
    Format a cross-reference link in markdown.

    Args:
        doc_path: Path to the document
        description: Link text
        section: Optional section header (anchor)
        line_number: Optional line number (for code files)

    Returns:
        Formatted markdown link

    Examples:
        >>> format_cross_reference("sim/FINDINGS.md", "adherence analysis")
        '[adherence analysis](sim/FINDINGS.md)'
        >>> format_cross_reference("sim/FINDINGS.md", "key results", section="key-results")
        '[key results](sim/FINDINGS.md#key-results)'
        >>> format_cross_reference("sim/model.py", "DoseParams", line_number=15)
        '[DoseParams](sim/model.py:15)'
    """
    if line_number is not None:
        return f"[{description}]({doc_path}:{line_number})"
    elif section:
        return f"[{description}]({doc_path}#{section})"
    else:
        return f"[{description}]({doc_path})"


def needs_more_reviews(doc_path: Path | str, minimum: int = 3) -> bool:
    """
    Check if a document needs more review passes.

    Args:
        doc_path: Path to the document
        minimum: Minimum number of reviews required (default: 3)

    Returns:
        True if document needs more reviews
    """
    metadata = load_meta_yaml(doc_path)
    if metadata is None:
        return True  # No metadata = definitely needs review
    return metadata.needs_more_reviews(minimum)


def get_latest_verdict(doc_path: Path | str) -> str | None:
    """
    Get the latest review verdict for a document.

    Args:
        doc_path: Path to the document

    Returns:
        Verdict string or None
    """
    metadata = load_meta_yaml(doc_path)
    if metadata is None:
        return None
    verdict = metadata.get_latest_verdict()
    return verdict.value if verdict else None


def find_documents_by_tag(root_dir: Path | str, tag: str) -> list[Path]:
    """
    Find all documents with a specific tag.

    Args:
        root_dir: Directory to search
        tag: Tag to search for

    Returns:
        List of document paths with the tag
    """
    root = Path(root_dir)
    results = []

    for meta_file in root.rglob("*.meta.yaml"):
        metadata = load_meta_yaml(meta_file.with_suffix(".md"))
        if metadata and tag in metadata.tags:
            # Return the document path, not the meta path
            doc_path = meta_file.with_suffix(".md")
            if doc_path.exists():
                results.append(doc_path)

    return results


def search_documents(root_dir: Path | str, query: str) -> list[tuple[Path, float]]:
    """
    Search documents by matching query against search_index and summary.

    This is a simple keyword match - for production, use proper embeddings.

    Args:
        root_dir: Directory to search
        query: Search query

    Returns:
        List of (document_path, relevance_score) tuples, sorted by relevance
    """
    root = Path(root_dir)
    results = []
    query_lower = query.lower()
    query_words = set(query_lower.split())

    for meta_file in root.rglob("*.meta.yaml"):
        try:
            metadata = load_meta_yaml(meta_file.with_suffix(".md"))
        except Exception:
            continue

        if metadata is None:
            continue

        # Calculate simple relevance score
        score = 0.0

        # Check search_index
        for phrase in metadata.search_index:
            phrase_lower = phrase.lower()
            if query_lower in phrase_lower:
                score += 2.0
            else:
                matching_words = sum(1 for word in query_words if word in phrase_lower)
                score += matching_words * 0.5

        # Check summary
        summary_lower = metadata.summary.lower()
        if query_lower in summary_lower:
            score += 1.5
        else:
            matching_words = sum(1 for word in query_words if word in summary_lower)
            score += matching_words * 0.3

        if score > 0:
            doc_path = meta_file.with_suffix(".md")
            if doc_path.exists():
                results.append((doc_path, score))

    # Sort by relevance
    results.sort(key=lambda x: x[1], reverse=True)
    return results
