#!/usr/bin/env python3
"""Polish CLI - Transform review-laden proposals into clean, well-structured documents.

This script manages the polish workflow:
1. Initializes a polish session with human decisions
2. Renames current proposal to draft-N
3. Prepares context from linked children
4. The actual polishing is done by a Task subagent

Usage:
    # Initialize a polish session
    uv run python scripts/polish.py init \\
        --proposal proposals/2511-xxxxx/proposal.md \\
        --decisions '{"environment": "1_atm_kr", "dice_first": "commit"}'

    # Resume an interrupted polish session
    uv run python scripts/polish.py resume <proposal-path> --json

    # List draft history for a proposal
    uv run python scripts/polish.py drafts <proposal-path>

The init command:
- Renames proposal.md → proposal-draft-N.md (preserving history)
- Creates HUMAN.md with decisions and session log
- Reads linked children and extracts key findings
- Outputs session info for the polish subagent
"""

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

REPO_ROOT = Path(__file__).parent.parent

# The template structure for polished proposals
PROPOSAL_TEMPLATE = """# {title}

## TL;DR

{tldr}

## Terminology

{terminology}

## Goals & Requirements

{goals}

## Axioms

{axioms}

## Constraints

{constraints}

## Architecture Overview

{architecture}

{domain_sections}

## Financial Model

{financial}

## Risks & Mitigations

{risks}

## Alternatives Considered

{alternatives}

## Open Questions

{open_questions}

## References

{references}
"""


def find_draft_number(proposal_dir: Path) -> int:
    """Find the next draft number for a proposal directory."""
    existing_drafts = list(proposal_dir.glob("proposal-draft-*.md"))
    if not existing_drafts:
        return 1

    numbers = []
    for draft in existing_drafts:
        match = re.search(r"proposal-draft-(\d+)\.md$", draft.name)
        if match:
            numbers.append(int(match.group(1)))

    return max(numbers) + 1 if numbers else 1


def read_meta_yaml(proposal_path: Path) -> dict:
    """Read the .meta.yaml file for a proposal."""
    import yaml

    meta_path = proposal_path.with_suffix(".meta.yaml")
    if not meta_path.exists():
        return {}

    with open(meta_path) as f:
        return yaml.safe_load(f) or {}


def find_linked_children(proposal_path: Path) -> list[dict]:
    """Find all child proposals/brainstorms linked from this proposal."""
    import yaml

    proposal_dir = proposal_path.parent
    _meta = read_meta_yaml(proposal_path)  # Reserved for future use

    children = []

    # Read proposal content to find links
    with open(proposal_path) as f:
        content = f.read()

    # Find proposal links: [text](../2511-xxxxx-name/proposal.md)
    proposal_pattern = r"\[([^\]]+)\]\(\.\./([^/]+)/proposal\.md\)"
    for match in re.finditer(proposal_pattern, content):
        link_text, dir_name = match.groups()
        child_path = proposal_dir.parent / dir_name / "proposal.md"
        if child_path.exists():
            child_meta = read_meta_yaml(child_path)
            children.append(
                {
                    "type": "proposal",
                    "path": str(child_path.relative_to(REPO_ROOT)),
                    "title": link_text,
                    "summary": child_meta.get("summary", ""),
                    "verdict": get_latest_verdict(child_path),
                }
            )

    # Find brainstorm links: [text](../../brainstorms/2511-xxxxx-name/)
    brainstorm_pattern = r"\[([^\]]+)\]\(\.\./\.\.\/brainstorms\/([^/)]+)\/?\)"
    for match in re.finditer(brainstorm_pattern, content):
        link_text, dir_name = match.groups()
        child_path = REPO_ROOT / "brainstorms" / dir_name / "README.md"
        if child_path.exists():
            child_meta_path = child_path.with_suffix(".meta.yaml")
            child_meta = {}
            if child_meta_path.exists():
                with open(child_meta_path) as f:
                    child_meta = yaml.safe_load(f) or {}
            children.append(
                {
                    "type": "brainstorm",
                    "path": str(child_path.relative_to(REPO_ROOT)),
                    "title": link_text,
                    "summary": child_meta.get("summary", ""),
                }
            )

    # Find deep-research links
    research_pattern = r"\[([^\]]+)\]\(\.\./\.\.\/deep-research\/([^/)]+)\/?"
    for match in re.finditer(research_pattern, content):
        link_text, dir_name = match.groups()
        child_path = REPO_ROOT / "deep-research" / dir_name / "report.md"
        if child_path.exists():
            children.append(
                {
                    "type": "deep-research",
                    "path": str(child_path.relative_to(REPO_ROOT)),
                    "title": link_text,
                    "summary": "",  # Could read from meta if needed
                }
            )

    return children


def get_latest_verdict(proposal_path: Path) -> str | None:
    """Get the latest review verdict for a proposal."""
    meta = read_meta_yaml(proposal_path)
    review_passes = meta.get("review_passes", [])
    if review_passes:
        return review_passes[-1].get("verdict")
    return None


def init_polish(args):
    """Initialize a polish session."""
    from lib.id import generate_id

    proposal_path = Path(args.proposal)
    if not proposal_path.is_absolute():
        proposal_path = REPO_ROOT / proposal_path

    if not proposal_path.exists():
        print(f"Error: Proposal not found: {proposal_path}", file=sys.stderr)
        sys.exit(1)

    proposal_dir = proposal_path.parent
    session_id = generate_id()

    # Parse decisions
    decisions = {}
    if args.decisions:
        try:
            decisions = json.loads(args.decisions)
        except json.JSONDecodeError as e:
            print(f"Error parsing decisions JSON: {e}", file=sys.stderr)
            sys.exit(1)

    # Find next draft number and rename
    draft_num = find_draft_number(proposal_dir)
    draft_path = proposal_dir / f"proposal-draft-{draft_num}.md"

    # Rename current proposal to draft
    proposal_path.rename(draft_path)
    print(f"Renamed {proposal_path.name} → {draft_path.name}")

    # Find linked children
    children = find_linked_children(draft_path)

    # Create/append to HUMAN.md
    human_log_path = proposal_dir / "HUMAN.md"
    timestamp = datetime.now(UTC).isoformat()

    human_log_entry = f"""
## Polish Session: {session_id}

**Timestamp**: {timestamp}
**Source Draft**: {draft_path.name}

### Human Decisions

"""
    if decisions:
        for key, value in decisions.items():
            human_log_entry += f"- **{key}**: {value}\n"
    else:
        human_log_entry += (
            "_No decisions provided. Agent should use defaults or ask for clarification._\n"
        )

    human_log_entry += f"""
### Linked Children ({len(children)} found)

"""
    for child in children:
        human_log_entry += f"- [{child['type']}] {child['title']}: {child['path']}\n"
        if child.get("summary"):
            human_log_entry += f"  - Summary: {child['summary'][:200]}...\n"
        if child.get("verdict"):
            human_log_entry += f"  - Verdict: {child['verdict']}\n"

    human_log_entry += "\n---\n"

    # Write or append to HUMAN.md
    mode = "a" if human_log_path.exists() else "w"
    header = (
        ""
        if human_log_path.exists()
        else "# Human Decision Log\n\nThis file tracks human decisions made during polish sessions.\n\n---\n"
    )
    with open(human_log_path, mode) as f:
        f.write(header + human_log_entry)

    print(f"Updated {human_log_path.name}")

    # Read the draft content for context
    with open(draft_path) as f:
        draft_content = f.read()

    # Check for scratchpad.md
    scratchpad_path = proposal_dir / "scratchpad.md"
    scratchpad_exists = scratchpad_path.exists()

    # Prepare session info for subagent
    result = {
        "session_id": session_id,
        "proposal_dir": str(proposal_dir.relative_to(REPO_ROOT)),
        "draft_path": str(draft_path.relative_to(REPO_ROOT)),
        "draft_number": draft_num,
        "target_path": str((proposal_dir / "proposal.md").relative_to(REPO_ROOT)),
        "human_log_path": str(human_log_path.relative_to(REPO_ROOT)),
        "scratchpad_path": str(scratchpad_path.relative_to(REPO_ROOT))
        if scratchpad_exists
        else None,
        "decisions": decisions,
        "children": children,
        "children_count": len(children),
        "draft_lines": len(draft_content.split("\n")),
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"\nPolish session initialized: {session_id}")
        print(f"  Draft: {result['draft_path']}")
        print(f"  Target: {result['target_path']}")
        print(f"  Children: {result['children_count']}")
        print(f"  Human log: {result['human_log_path']}")
        print("\nNext: Spawn polish subagent with this session info")

    return result


def resume_polish(args):
    """Get info for resuming a polish session."""
    proposal_path = Path(args.proposal)
    if not proposal_path.is_absolute():
        proposal_path = REPO_ROOT / proposal_path

    proposal_dir = proposal_path.parent
    if proposal_path.name != "proposal.md":
        # They passed a directory or draft file
        if proposal_path.is_dir():
            proposal_dir = proposal_path
        else:
            proposal_dir = proposal_path.parent

    # Find the latest draft
    drafts = sorted(proposal_dir.glob("proposal-draft-*.md"))
    if not drafts:
        print(f"Error: No drafts found in {proposal_dir}", file=sys.stderr)
        sys.exit(1)

    latest_draft = drafts[-1]
    draft_num = int(re.search(r"draft-(\d+)", latest_draft.name).group(1))

    # Check if proposal.md exists (in-progress)
    proposal_exists = (proposal_dir / "proposal.md").exists()

    # Read HUMAN.md for decisions (reserved for future use)
    human_log_path = proposal_dir / "HUMAN.md"
    _decisions = {}  # Reserved for future decision parsing
    if human_log_path.exists():
        with open(human_log_path) as f:
            _content = f.read()  # Reserved for future parsing
        # TODO: Parse last session's decisions (simple pattern matching)

    children = find_linked_children(latest_draft)

    # Check for scratchpad.md
    scratchpad_path = proposal_dir / "scratchpad.md"
    scratchpad_exists = scratchpad_path.exists()

    result = {
        "proposal_dir": str(proposal_dir.relative_to(REPO_ROOT)),
        "latest_draft": str(latest_draft.relative_to(REPO_ROOT)),
        "draft_number": draft_num,
        "proposal_exists": proposal_exists,
        "target_path": str((proposal_dir / "proposal.md").relative_to(REPO_ROOT)),
        "human_log_path": str(human_log_path.relative_to(REPO_ROOT)),
        "scratchpad_path": str(scratchpad_path.relative_to(REPO_ROOT))
        if scratchpad_exists
        else None,
        "children": children,
        "children_count": len(children),
        "status": "in_progress" if proposal_exists else "needs_start",
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("\nPolish session info:")
        print(f"  Latest draft: {result['latest_draft']}")
        print(f"  Status: {result['status']}")
        print(f"  Children: {result['children_count']}")

    return result


def list_drafts(args):
    """List draft history for a proposal."""
    proposal_path = Path(args.proposal)
    if not proposal_path.is_absolute():
        proposal_path = REPO_ROOT / proposal_path

    proposal_dir = proposal_path.parent if proposal_path.name.endswith(".md") else proposal_path

    drafts = sorted(proposal_dir.glob("proposal-draft-*.md"))
    proposal_exists = (proposal_dir / "proposal.md").exists()

    result = {
        "proposal_dir": str(proposal_dir.relative_to(REPO_ROOT)),
        "drafts": [str(d.relative_to(REPO_ROOT)) for d in drafts],
        "draft_count": len(drafts),
        "current_proposal_exists": proposal_exists,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"\nDraft history for {proposal_dir.name}:")
        for draft in drafts:
            print(f"  - {draft.name}")
        if proposal_exists:
            print("  - proposal.md (current)")
        else:
            print("\n  No current proposal.md - polish in progress or needed")

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Polish proposals into clean, well-structured documents"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # init command
    init_parser = subparsers.add_parser(
        "init",
        help="Initialize a polish session",
    )
    init_parser.add_argument(
        "--proposal",
        "-p",
        required=True,
        help="Path to proposal.md to polish",
    )
    init_parser.add_argument(
        "--decisions",
        "-d",
        help='JSON string with human decisions (e.g., \'{"environment": "1_atm_kr"}\')',
    )
    init_parser.add_argument(
        "--json",
        "-j",
        action="store_true",
        help="Output as JSON",
    )

    # resume command
    resume_parser = subparsers.add_parser(
        "resume",
        help="Get info for resuming a polish session",
    )
    resume_parser.add_argument(
        "proposal",
        help="Path to proposal directory or file",
    )
    resume_parser.add_argument(
        "--json",
        "-j",
        action="store_true",
        help="Output as JSON",
    )

    # drafts command
    drafts_parser = subparsers.add_parser(
        "drafts",
        help="List draft history for a proposal",
    )
    drafts_parser.add_argument(
        "proposal",
        help="Path to proposal directory or file",
    )
    drafts_parser.add_argument(
        "--json",
        "-j",
        action="store_true",
        help="Output as JSON",
    )

    args = parser.parse_args()

    if args.command == "init":
        init_polish(args)
    elif args.command == "resume":
        resume_polish(args)
    elif args.command == "drafts":
        list_drafts(args)


if __name__ == "__main__":
    main()
