#!/usr/bin/env python3
"""Brainstorm CLI - Initialize and manage creative brainstorming sessions.

This script creates the directory structure and metadata for a new brainstorm
session. The actual brainstorming is performed by a Task subagent that uses
creative problem-solving techniques and local search.

Usage:
    # Initialize a new brainstorm session
    uv run python scripts/brainstorm.py init \\
        --title "Supplement Timing Optimization" \\
        --name "supplement_timing" \\
        --query "How should the user time their supplements for optimal absorption?" \\
        --context "Multiple supplements, some compete for absorption, some need food." \\
        --goal-id "2512-xxxxx"

    # List recent brainstorm sessions
    uv run python scripts/brainstorm.py list

    # Finalize a brainstorm session (update with summary and key ideas)
    uv run python scripts/brainstorm.py finalize \\
        --id "2512-xxxxx" \\
        --summary "Key insight: split B vitamins from minerals, take fat-soluble with meals..." \\
        --ideas "Morning: methylated Bs|With lunch: D3/K2|Evening: Mg/Zn|..."

    # Get info for resuming an interrupted brainstorm
    uv run python scripts/brainstorm.py resume 2511-xxxxx --json

The script outputs JSON with the created paths, which the calling agent
uses to know where to write scratchpad notes and the final report.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def init_brainstorm(args):
    """Initialize a new brainstorm session."""
    from lib.create import create_brainstorm
    from lib.session import get_provenance

    # Create provenance
    try:
        provenance = get_provenance(f"Initializing brainstorm: {args.title}")
    except Exception:
        from lib.entities.base import Provenance

        provenance = Provenance(
            conversation_id="cli",
            context_summary=f"Brainstorm initialization: {args.title}",
            full_log_path="",
        )

    # Create the brainstorm session
    brainstorm = create_brainstorm(
        title=args.title,
        description=args.description or args.query,
        goal_id=args.goal_id,
        directory_name=args.name,
        provenance=provenance,
        provenance_why=args.why or f"Brainstorm requested: {args.query[:100]}",
        query=args.query,
        context=args.context,
        proposal_id=args.proposal_id,
        tags=args.tags.split(",") if args.tags else [],
    )

    # Output JSON for agent consumption
    result = {
        "id": brainstorm.id,
        "title": brainstorm.title,
        "directory_path": brainstorm.directory_path,
        "readme_path": str(Path(brainstorm.directory_path) / "README.md"),
        "scratchpad_path": brainstorm.scratchpad_path,
        "query": brainstorm.query,
        "context": brainstorm.context,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Created brainstorm: {brainstorm.id}-{args.name}")
        print(f"  Directory: {brainstorm.directory_path}")
        print(f"  README: {result['readme_path']}")
        print(f"  Scratchpad: {brainstorm.scratchpad_path}")

    return result


def list_brainstorms(args):
    """List recent brainstorm sessions."""
    from lib.entities.brainstorm import Brainstorm
    from lib.storage.yaml_store import load_entities

    brainstorms_path = Path("agent-state/brainstorms/active.yaml")
    if not brainstorms_path.exists():
        print("No brainstorm sessions found.")
        return

    all_brainstorms = load_entities(brainstorms_path, Brainstorm)

    if args.json:
        results = [
            {
                "id": b.id,
                "title": b.title,
                "status": b.status.value,
                "summary": b.summary,
                "directory": b.directory_path,
                "query": b.query,
            }
            for b in all_brainstorms
        ]
        print(json.dumps(results, indent=2))
    else:
        print(f"Found {len(all_brainstorms)} brainstorm session(s):\n")
        for b in sorted(all_brainstorms, key=lambda x: x.created_at, reverse=True):
            status_icon = {
                "active": "🔄",
                "paused": "⏸️",
                "completed": "✅",
                "archived": "📦",
            }.get(b.status.value, "?")
            print(f"{status_icon} [{b.id}] {b.title}")
            print(f"   Status: {b.status.value}")
            print(f"   Directory: {b.directory_path}")
            if b.query:
                print(f"   Query: {b.query[:80]}...")
            if b.summary:
                print(f"   Summary: {b.summary[:100]}...")
            print()


def finalize_brainstorm(args):
    """Finalize a brainstorm session with summary and key ideas."""
    from lib.create import update_brainstorm

    brainstorm = update_brainstorm(
        brainstorm_id=args.id,
        summary=args.summary,
        key_ideas=args.ideas.split("|") if args.ideas else None,
        status="completed",
        tags=args.tags.split(",") if args.tags else None,
    )

    if brainstorm is None:
        print(f"Error: Brainstorm session {args.id} not found", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(
            json.dumps(
                {
                    "id": brainstorm.id,
                    "status": brainstorm.status.value,
                    "summary": brainstorm.summary,
                    "key_ideas": brainstorm.key_ideas,
                },
                indent=2,
            )
        )
    else:
        print(f"Finalized brainstorm: {brainstorm.id}")
        print(f"  Summary: {brainstorm.summary[:100]}...")
        print(f"  Key ideas: {len(brainstorm.key_ideas)} recorded")


def resume_brainstorm(args):
    """Get info for resuming an existing brainstorm session.

    Outputs the brainstorm session details so a subagent can continue work.
    The subagent should:
    1. Read the existing scratchpad.md and README.md to understand progress
    2. Continue from where it left off
    3. Update README.md with new findings
    """
    from lib.entities.brainstorm import Brainstorm
    from lib.storage.yaml_store import load_entities

    brainstorms_path = Path("agent-state/brainstorms/active.yaml")
    if not brainstorms_path.exists():
        print("Error: No brainstorm sessions found", file=sys.stderr)
        sys.exit(1)

    all_brainstorms = load_entities(brainstorms_path, Brainstorm)

    # Find by ID or directory path
    brainstorm = None
    search_term = args.id_or_dir

    for b in all_brainstorms:
        if b.id == search_term or search_term in b.directory_path:
            brainstorm = b
            break

    if brainstorm is None:
        print(f"Error: Brainstorm session '{search_term}' not found", file=sys.stderr)
        print("Available sessions:", file=sys.stderr)
        for b in all_brainstorms:
            print(f"  {b.id}: {b.directory_path}", file=sys.stderr)
        sys.exit(1)

    # Read current state of files
    readme_path = Path(brainstorm.directory_path) / "README.md"
    scratchpad_path = Path(brainstorm.scratchpad_path) if brainstorm.scratchpad_path else None

    readme_content = readme_path.read_text() if readme_path.exists() else ""
    scratchpad_content = (
        scratchpad_path.read_text() if scratchpad_path and scratchpad_path.exists() else ""
    )

    result = {
        "id": brainstorm.id,
        "title": brainstorm.title,
        "query": brainstorm.query,
        "context": brainstorm.context,
        "status": brainstorm.status.value,
        "directory_path": brainstorm.directory_path,
        "readme_path": str(readme_path),
        "scratchpad_path": brainstorm.scratchpad_path,
        "readme_lines": len(readme_content.splitlines()),
        "scratchpad_lines": len(scratchpad_content.splitlines()),
        "key_ideas_count": len(brainstorm.key_ideas),
        "summary": brainstorm.summary,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Brainstorm session: {brainstorm.id} - {brainstorm.title}")
        print(f"  Status: {brainstorm.status.value}")
        if brainstorm.query:
            print(f"  Query: {brainstorm.query[:100]}...")
        print(f"  Directory: {brainstorm.directory_path}")
        print(f"  README: {result['readme_lines']} lines")
        print(f"  Scratchpad: {result['scratchpad_lines']} lines")
        print(f"  Key ideas: {result['key_ideas_count']}")
        print()
        print("To resume, use the brainstorm subagent with:")
        print('  Task(subagent_type="brainstorm", prompt="""')
        print(f"  Resume brainstorm: {brainstorm.directory_path}")
        print(f"  Original query: {brainstorm.query}")
        print('  """)')

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Brainstorm CLI - Initialize and manage creative brainstorming sessions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s init --title "<Topic>" --name "<topic_slug>" --query "<research question>" --goal-id "2512-xxxxx"
  %(prog)s list
  %(prog)s finalize --id "2512-xxxxx" --summary "Key findings..."

For programmatic usage, add --json flag for JSON output.
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # init command
    init_parser = subparsers.add_parser("init", help="Initialize a new brainstorm")
    init_parser.add_argument("--title", "-t", required=True, help="Brainstorm title")
    init_parser.add_argument(
        "--name",
        "-n",
        required=True,
        help="Semantic name with underscores (e.g., lpa_reduction)",
    )
    init_parser.add_argument("--query", "-q", required=True, help="Problem/question to brainstorm")
    init_parser.add_argument(
        "--context", "-c", default="", help="Background context for the problem"
    )
    init_parser.add_argument("--description", "-d", help="Detailed description (defaults to query)")
    init_parser.add_argument("--why", "-w", help="Provenance: why this brainstorm now")
    init_parser.add_argument("--goal-id", required=True, help="Related goal ID")
    init_parser.add_argument("--proposal-id", help="Related proposal ID")
    init_parser.add_argument("--tags", help="Comma-separated tags")
    init_parser.add_argument(
        "--json", action="store_true", help="Output JSON for agent consumption"
    )

    # list command
    list_parser = subparsers.add_parser("list", help="List brainstorm sessions")
    list_parser.add_argument("--json", action="store_true", help="Output JSON")

    # finalize command
    finalize_parser = subparsers.add_parser("finalize", help="Finalize a brainstorm session")
    finalize_parser.add_argument("--id", required=True, help="Brainstorm ID")
    finalize_parser.add_argument("--summary", "-s", required=True, help="Final summary")
    finalize_parser.add_argument("--ideas", "-i", help="Key ideas separated by |")
    finalize_parser.add_argument("--tags", help="Update tags (comma-separated)")
    finalize_parser.add_argument("--json", action="store_true", help="Output JSON")

    # resume command
    resume_parser = subparsers.add_parser(
        "resume", help="Get info for resuming an existing brainstorm session"
    )
    resume_parser.add_argument(
        "id_or_dir", help="Brainstorm ID or directory path (partial match supported)"
    )
    resume_parser.add_argument("--json", action="store_true", help="Output JSON")

    args = parser.parse_args()

    if args.command == "init":
        init_brainstorm(args)
    elif args.command == "list":
        list_brainstorms(args)
    elif args.command == "finalize":
        finalize_brainstorm(args)
    elif args.command == "resume":
        resume_brainstorm(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
