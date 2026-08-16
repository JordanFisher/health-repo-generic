"""External document management for Health-Repo.

Manages external documents (papers, conversations, proposals, etc.) with ID tracking.

Usage:
    from lib.external_docs import ensure_doc_ids, open_doc, list_docs, save_external_document

    # Save a downloaded document with metadata
    doc_id, path = save_external_document(
        content="...",
        filename="article-title.md",
        source_url="https://example.com/article",
        summary="Summary of what this document says",
        provenance_why="Found during research on topic X",
    )

    # Assign IDs to any untracked docs
    ensure_doc_ids()

    # Open a document by ID
    content = open_doc("2511-xY7kP")

    # List all tracked docs
    docs = list_docs()
"""

import re
from datetime import UTC, datetime
from pathlib import Path

import yaml

from lib.entities.document_metadata import DocProvenance, DocType, DocumentMetadata
from lib.id import generate_id

# Repository root
REPO_ROOT = Path(__file__).parent.parent
EXTERNAL_DOCS_DIR = REPO_ROOT / "external-docs"

# Pattern to match ID prefix: YYMM-XXXXX_
ID_PREFIX_PATTERN = re.compile(r"^(\d{4}-[a-zA-Z0-9]{5})_(.+)$")


def _has_id_prefix(filename: str) -> tuple[str | None, str]:
    """
    Check if filename has an ID prefix.

    Returns:
        Tuple of (id_or_none, rest_of_filename)
    """
    match = ID_PREFIX_PATTERN.match(filename)
    if match:
        return match.group(1), match.group(2)
    return None, filename


def ensure_doc_ids(directory: Path | None = None) -> list[tuple[str, str, Path]]:
    """
    Ensure all documents in external-docs have ID prefixes.

    Renames files without IDs to add an ID prefix.

    Args:
        directory: Directory to scan (defaults to external-docs/)

    Returns:
        List of (id, original_name, new_path) for files that were renamed
    """
    doc_dir = directory or EXTERNAL_DOCS_DIR
    if not doc_dir.exists():
        doc_dir.mkdir(parents=True)
        return []

    renamed = []

    for file_path in doc_dir.iterdir():
        if file_path.is_file() and not file_path.name.startswith("."):
            existing_id, rest = _has_id_prefix(file_path.name)

            if existing_id is None:
                # Generate new ID and rename
                new_id = generate_id()
                new_name = f"{new_id}_{file_path.name}"
                new_path = file_path.parent / new_name

                file_path.rename(new_path)
                renamed.append((new_id, file_path.name, new_path))
                print(f"Assigned ID {new_id} to: {file_path.name}")

    return renamed


def open_doc(doc_id: str, directory: Path | None = None) -> str:
    """
    Open an external document by its ID.

    Args:
        doc_id: The document ID (e.g., "2511-xY7kP")
        directory: Directory to search (defaults to external-docs/)

    Returns:
        The document content as a string

    Raises:
        FileNotFoundError: If no document with that ID exists
    """
    doc_dir = directory or EXTERNAL_DOCS_DIR

    if not doc_dir.exists():
        raise FileNotFoundError(f"External docs directory not found: {doc_dir}")

    # Search for file with matching ID prefix
    for file_path in doc_dir.iterdir():
        if file_path.is_file():
            existing_id, _ = _has_id_prefix(file_path.name)
            if existing_id == doc_id:
                return file_path.read_text()

    raise FileNotFoundError(f"No document found with ID: {doc_id}")


def get_doc_path(doc_id: str, directory: Path | None = None) -> Path:
    """
    Get the path to an external document by its ID.

    Args:
        doc_id: The document ID
        directory: Directory to search (defaults to external-docs/)

    Returns:
        Path to the document

    Raises:
        FileNotFoundError: If no document with that ID exists
    """
    doc_dir = directory or EXTERNAL_DOCS_DIR

    if not doc_dir.exists():
        raise FileNotFoundError(f"External docs directory not found: {doc_dir}")

    for file_path in doc_dir.iterdir():
        if file_path.is_file():
            existing_id, _ = _has_id_prefix(file_path.name)
            if existing_id == doc_id:
                return file_path

    raise FileNotFoundError(f"No document found with ID: {doc_id}")


def list_docs(directory: Path | None = None) -> list[dict]:
    """
    List all external documents with their IDs.

    Args:
        directory: Directory to scan (defaults to external-docs/)

    Returns:
        List of dicts with 'id', 'name', 'path', 'size_kb' keys
    """
    doc_dir = directory or EXTERNAL_DOCS_DIR

    if not doc_dir.exists():
        return []

    docs = []
    for file_path in doc_dir.iterdir():
        if file_path.is_file() and not file_path.name.startswith("."):
            doc_id, rest = _has_id_prefix(file_path.name)
            docs.append(
                {
                    "id": doc_id,
                    "name": rest if doc_id else file_path.name,
                    "path": file_path,
                    "size_kb": round(file_path.stat().st_size / 1024, 1),
                }
            )

    return sorted(docs, key=lambda d: d["name"])


def doc_provenance_why(doc_id: str, context: str) -> str:
    """
    Generate a standardized provenance_why string for entities sourced from external docs.

    Args:
        doc_id: The source document ID
        context: Additional context about what was extracted

    Returns:
        Formatted provenance_why string

    Example:
        provenance_why = doc_provenance_why("2511-xY7kP", "Key insight about e-beam parallelization")
        # Returns: "Extracted from external doc 2511-xY7kP: Key insight about e-beam parallelization"
    """
    return f"Extracted from external doc {doc_id}: {context}"


def save_external_document(
    content: str,
    filename: str,
    source_url: str,
    summary: str,
    provenance_why: str,
    source_title: str | None = None,
    search_index: list[str] | None = None,
    tags: list[str] | None = None,
    directory: Path | None = None,
) -> tuple[str, Path]:
    """
    Save an external document with ID and metadata.

    Use this after WebFetch/WebSearch to persist important documents.

    Args:
        content: The document content
        filename: Base filename (without ID prefix)
        source_url: Original URL
        summary: 2-3 sentence summary of the document
        provenance_why: Why this document was downloaded (e.g., "Research on lipid targets")
        source_title: Original title from the source
        search_index: Phrases for LLM search matching
        tags: Categorization tags
        directory: Directory to save to (defaults to external-docs/)

    Returns:
        Tuple of (doc_id, file_path)

    Example:
        doc_id, path = save_external_document(
            content=fetched_content,
            filename="2026-lipid-guideline-update.md",
            source_url="https://example.com/lipid-guideline-2026",
            summary="2026 lipid guideline update; lower ApoB target for high-risk patients.",
            provenance_why="Research on current lipid targets",
            tags=["cardiovascular", "guidelines", "evidence"],
        )
    """
    doc_dir = directory or EXTERNAL_DOCS_DIR
    doc_dir.mkdir(parents=True, exist_ok=True)

    # Generate ID and full filename
    doc_id = generate_id()
    full_filename = f"{doc_id}_{filename}"
    file_path = doc_dir / full_filename

    # Write the document
    file_path.write_text(content)

    # Create metadata
    metadata = DocumentMetadata(
        doc_type=DocType.EXTERNAL,
        provenance=DocProvenance.DOWNLOAD,
        provenance_why=provenance_why,
        downloaded_at=datetime.now(UTC),
        source_url=source_url,
        source_title=source_title,
        summary=summary,
        search_index=search_index or [summary[:100]],
        tags=tags or [],
    )

    # Save metadata
    meta_path = file_path.with_suffix(".meta.yaml")
    data = metadata.model_dump(mode="json")
    with open(meta_path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)

    print(f"Saved external doc {doc_id}: {filename}")
    return doc_id, file_path


def get_doc_metadata(doc_id: str, directory: Path | None = None) -> DocumentMetadata | None:
    """
    Get metadata for an external document.

    Args:
        doc_id: The document ID
        directory: Directory to search (defaults to external-docs/)

    Returns:
        DocumentMetadata if exists, None otherwise
    """
    doc_dir = directory or EXTERNAL_DOCS_DIR

    if not doc_dir.exists():
        return None

    for file_path in doc_dir.iterdir():
        if file_path.is_file() and not file_path.name.endswith(".meta.yaml"):
            existing_id, _ = _has_id_prefix(file_path.name)
            if existing_id == doc_id:
                meta_path = file_path.with_suffix(".meta.yaml")
                if meta_path.exists():
                    with open(meta_path) as f:
                        data = yaml.safe_load(f)
                    return DocumentMetadata(**data)
                return None

    return None
