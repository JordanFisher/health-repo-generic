#!/usr/bin/env python3
"""Expand a proposal by inlining all referenced documents.

This script creates a self-contained version of a proposal with all
linked documents included as appendices. This is useful for getting
comprehensive second opinions.

Usage:
    uv run python scripts/expand_proposal.py <proposal_path> [--output <path>]

Example:
    uv run python scripts/expand_proposal.py proposals/2512-xxxxx-cardiovascular-optimization/proposal.md
"""

import argparse
import re
from pathlib import Path


def strip_frontmatter(content: str) -> str:
    """Strip YAML frontmatter from markdown content.

    Frontmatter is a YAML block at the start of the file delimited by ---.
    """
    if not content.startswith("---"):
        return content

    # Find the closing ---
    lines = content.split("\n")
    in_frontmatter = False
    end_index = 0

    for i, line in enumerate(lines):
        if i == 0 and line.strip() == "---":
            in_frontmatter = True
            continue
        if in_frontmatter and line.strip() == "---":
            end_index = i + 1
            break

    if end_index > 0:
        # Skip frontmatter and any blank lines immediately after
        remaining = lines[end_index:]
        while remaining and not remaining[0].strip():
            remaining = remaining[1:]
        return "\n".join(remaining)

    return content


def extract_markdown_links(content: str) -> list[tuple[str, str]]:
    """Extract all markdown links from content.

    Returns list of (display_text, url) tuples.
    """
    # Match [text](url) pattern, excluding images ![...]
    pattern = r"(?<!!)\[([^\]]+)\]\(([^)]+)\)"
    return re.findall(pattern, content)


def resolve_link_path(link: str, source_file: Path, repo_root: Path) -> Path | None:
    """Resolve a link to an absolute path.

    Args:
        link: The link URL from markdown
        source_file: The file containing the link
        repo_root: Repository root directory

    Returns:
        Resolved Path or None if not a local file
    """
    # Skip external links
    if link.startswith(("http://", "https://", "mailto:", "#")):
        return None

    # Remove anchor fragments
    link_path = link.split("#")[0]
    if not link_path:
        return None

    # Resolve relative paths
    if link_path.startswith("/"):
        resolved = repo_root / link_path.lstrip("/")
    else:
        resolved = (source_file.parent / link_path).resolve()

    # Check if it exists and is a file
    if resolved.exists() and resolved.is_file():
        return resolved

    return None


def collect_referenced_files(
    source_file: Path,
    repo_root: Path,
    max_depth: int = 2,
    current_depth: int = 0,
    visited: set[Path] | None = None,
) -> dict[Path, str]:
    """Recursively collect all referenced files.

    Args:
        source_file: Starting file
        repo_root: Repository root
        max_depth: Maximum recursion depth
        current_depth: Current recursion depth
        visited: Set of already visited files

    Returns:
        Dict mapping file paths to their content
    """
    if visited is None:
        visited = set()

    if current_depth > max_depth or source_file in visited:
        return {}

    visited.add(source_file)
    result: dict[Path, str] = {}

    if not source_file.exists():
        return result

    content = source_file.read_text()
    links = extract_markdown_links(content)

    for _, url in links:
        resolved = resolve_link_path(url, source_file, repo_root)
        if resolved and resolved not in visited:
            # Only include markdown and text files (skip YAML data files)
            if resolved.suffix in (".md", ".txt"):
                try:
                    content = resolved.read_text()
                    # Strip frontmatter from markdown files
                    if resolved.suffix == ".md":
                        content = strip_frontmatter(content)
                    result[resolved] = content
                    # Recursively collect from this file
                    sub_refs = collect_referenced_files(
                        resolved, repo_root, max_depth, current_depth + 1, visited
                    )
                    result.update(sub_refs)
                except Exception:
                    pass  # Skip files we can't read

    return result


def create_appendix_header(filepath: Path, repo_root: Path) -> str:
    """Create a header for an appendix section."""
    relative = filepath.relative_to(repo_root)
    anchor = str(relative).replace("/", "-").replace(".", "-").lower()
    return f'\n---\n\n## Appendix: {relative}\n\n<a id="{anchor}"></a>\n\n'


def update_links_to_appendix(content: str, link_mapping: dict[str, str]) -> str:
    """Update links in content to point to appendix anchors."""
    result = content
    for original_link, anchor in link_mapping.items():
        # Replace the link URL while preserving the display text
        pattern = rf"(\[[^\]]+\])\({re.escape(original_link)}(?:#[^)]*)?\)"
        replacement = rf"\1(#{anchor})"
        result = re.sub(pattern, replacement, result)
    return result


def expand_proposal(
    proposal_path: Path,
    output_path: Path | None = None,
    max_depth: int = 2,
) -> Path:
    """Create an expanded version of a proposal with all references inlined.

    Args:
        proposal_path: Path to the proposal file
        output_path: Optional output path (defaults to proposal_expanded.md)
        max_depth: Maximum depth for recursive link resolution

    Returns:
        Path to the expanded proposal
    """
    repo_root = Path(__file__).parent.parent.resolve()

    # Resolve proposal path to absolute
    proposal_path = proposal_path.resolve()

    if not proposal_path.exists():
        raise FileNotFoundError(f"Proposal not found: {proposal_path}")

    # Determine output path
    if output_path is None:
        output_path = proposal_path.parent / "proposal_expanded.md"

    # Read the main proposal and strip frontmatter
    main_content = strip_frontmatter(proposal_path.read_text())

    # Collect all referenced files
    referenced_files = collect_referenced_files(proposal_path, repo_root, max_depth)

    if not referenced_files:
        # No references, just copy the file
        output_path.write_text(main_content)
        return output_path

    # Build link mapping (original link -> anchor)
    link_mapping: dict[str, str] = {}
    for filepath in referenced_files:
        relative = filepath.relative_to(repo_root)
        # Find links in main content that point to this file
        for _, url in extract_markdown_links(main_content):
            resolved = resolve_link_path(url, proposal_path, repo_root)
            if resolved == filepath:
                anchor = str(relative).replace("/", "-").replace(".", "-").lower()
                link_mapping[url] = anchor

    # Update main content with appendix links
    updated_content = update_links_to_appendix(main_content, link_mapping)

    # Add header noting this is expanded
    header = f"""<!--
EXPANDED PROPOSAL
=================
This is an auto-generated expanded version of the proposal with all
referenced documents inlined as appendices. Generated for comprehensive review.

Original: {proposal_path.relative_to(repo_root)}
Referenced documents: {len(referenced_files)}
-->

"""

    # Build appendices
    appendices = (
        "\n\n---\n\n# Appendices\n\nThe following documents are referenced by this proposal.\n"
    )

    for filepath, content in sorted(referenced_files.items()):
        appendices += create_appendix_header(filepath, repo_root)
        # Indent content slightly for visual separation
        appendices += content
        appendices += "\n"

    # Combine everything
    expanded = header + updated_content + appendices

    output_path.write_text(expanded)
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Expand a proposal by inlining referenced documents"
    )
    parser.add_argument("proposal", type=Path, help="Path to the proposal file")
    parser.add_argument(
        "--output", "-o", type=Path, help="Output path (default: proposal_expanded.md)"
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=2,
        help="Maximum recursion depth for link resolution (default: 2)",
    )

    args = parser.parse_args()

    output = expand_proposal(args.proposal, args.output, args.max_depth)
    print(f"Expanded proposal written to: {output}")
    print(f"Total size: {output.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
