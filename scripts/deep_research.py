#!/usr/bin/env python3
"""Deep Research CLI - Initialize and manage deep research sessions.

This script creates the directory structure and metadata for a new deep research
session. The actual research is performed by a Task subagent with WebSearch/WebFetch.

Usage:
    # Initialize a new deep research session
    uv run python scripts/deep_research.py init \\
        --title "<Intervention> Efficacy for <Condition>" \\
        --name "pcsk9_lpa_efficacy" \\
        --query "How effective is <intervention> for <outcome>?" \\
        --context "<relevant profile detail>, evaluating <intervention>"

    # With optional links
    uv run python scripts/deep_research.py init \\
        --title "their genetic variants and Homocysteine" \\
        --name "topic_slug" \\
        --query "What B vitamin protocols best address homocysteine in their genetic variants?" \\
        --context "Supporting research for methylation optimization" \\
        --proposal-id "2512-xxxxx" \\
        --goal-id "2512-yyyyy"

    # List recent deep research sessions
    uv run python scripts/deep_research.py list

    # Finalize a research session (update metadata with summary)
    uv run python scripts/deep_research.py finalize \\
        --id "2511-xxxxx" \\
        --summary "Key finding: effect size is modest but consistent..."

The script outputs JSON with the created paths, which the calling agent
uses to know where to write scratchpad notes and the final report.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def init_research(args):
    """Initialize a new deep research session."""
    from lib.create import create_deep_research
    from lib.session import get_provenance

    # Create provenance
    try:
        provenance = get_provenance(f"Initializing deep research: {args.title}")
    except Exception:
        from lib.entities.base import Provenance

        provenance = Provenance(
            conversation_id="cli",
            context_summary=f"Deep research initialization: {args.title}",
            full_log_path="",
        )

    # Create the research session
    research = create_deep_research(
        title=args.title,
        semantic_name=args.name,
        query=args.query,
        context=args.context,
        provenance=provenance,
        provenance_why=args.why or f"Deep research requested: {args.query[:100]}",
        goal_id=args.goal_id,
        proposal_id=args.proposal_id,
        brainstorm_id=args.brainstorm_id,
        tags=args.tags.split(",") if args.tags else [],
    )

    # Output JSON for agent consumption
    result = {
        "id": research.id,
        "title": research.title,
        "semantic_name": research.semantic_name,
        "directory_path": research.directory_path,
        "report_path": research.report_path,
        "scratchpad_path": research.scratchpad_path,
        "references_dir": str(Path(research.directory_path) / "references"),
        "query": research.query,
        "context": research.context,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Created deep research: {research.id}-{research.semantic_name}")
        print(f"  Directory: {research.directory_path}")
        print(f"  Report: {research.report_path}")
        print(f"  Scratchpad: {research.scratchpad_path}")
        print(f"  References: {result['references_dir']}")

    return result


def list_research(args):
    """List recent deep research sessions."""
    from lib.entities.deep_research import DeepResearch
    from lib.storage.yaml_store import load_jsonl

    log_path = Path("agent-state/deep-research/log.jsonl")
    if not log_path.exists():
        print("No deep research sessions found.")
        return

    all_research = load_jsonl(log_path, DeepResearch)

    if args.json:
        results = [
            {
                "id": r.id,
                "title": r.title,
                "status": r.status.value,
                "summary": r.summary,
                "directory": r.directory_path,
            }
            for r in all_research
        ]
        print(json.dumps(results, indent=2))
    else:
        print(f"Found {len(all_research)} deep research session(s):\n")
        for r in sorted(all_research, key=lambda x: x.created_at, reverse=True):
            status_icon = {
                "in_progress": "🔄",
                "completed": "✅",
                "failed": "❌",
            }.get(r.status.value, "?")
            print(f"{status_icon} [{r.id}] {r.title}")
            print(f"   Status: {r.status.value}")
            print(f"   Directory: {r.directory_path}")
            if r.summary:
                print(f"   Summary: {r.summary[:100]}...")
            print()


def finalize_research(args):
    """Finalize a research session with summary and findings."""
    from lib.create import update_deep_research
    from lib.entities.deep_research import DeepResearchStatus

    research = update_deep_research(
        research_id=args.id,
        summary=args.summary,
        key_findings=args.findings.split("|") if args.findings else None,
        status=DeepResearchStatus.COMPLETED,
        tags=args.tags.split(",") if args.tags else None,
    )

    if research is None:
        print(f"Error: Research session {args.id} not found", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(
            json.dumps(
                {
                    "id": research.id,
                    "status": research.status.value,
                    "summary": research.summary,
                    "key_findings": research.key_findings,
                },
                indent=2,
            )
        )
    else:
        print(f"Finalized research: {research.id}")
        print(f"  Summary: {research.summary[:100]}...")


def resume_research(args):
    """Get info for resuming an existing deep research session.

    Outputs the research session details so a subagent can continue work.
    The subagent should:
    1. Read the existing scratchpad.md and report.md to understand progress
    2. Continue from where it left off
    3. Update the report.md with new findings
    """
    from lib.entities.deep_research import DeepResearch
    from lib.storage.yaml_store import load_jsonl

    log_path = Path("agent-state/deep-research/log.jsonl")
    if not log_path.exists():
        print("Error: No deep research sessions found", file=sys.stderr)
        sys.exit(1)

    all_research = load_jsonl(log_path, DeepResearch)

    # Find by ID or directory path
    research = None
    search_term = args.id_or_dir

    for r in all_research:
        if r.id == search_term or search_term in r.directory_path:
            research = r
            break

    if research is None:
        print(f"Error: Research session '{search_term}' not found", file=sys.stderr)
        print("Available sessions:", file=sys.stderr)
        for r in all_research:
            print(f"  {r.id}: {r.directory_path}", file=sys.stderr)
        sys.exit(1)

    # Read current state of files
    report_path = Path(research.report_path)
    scratchpad_path = Path(research.scratchpad_path)
    references_dir = Path(research.directory_path) / "references"

    report_content = report_path.read_text() if report_path.exists() else ""
    scratchpad_content = scratchpad_path.read_text() if scratchpad_path.exists() else ""

    # Count references
    ref_count = len(list(references_dir.glob("*"))) if references_dir.exists() else 0

    result = {
        "id": research.id,
        "title": research.title,
        "semantic_name": research.semantic_name,
        "query": research.query,
        "context": research.context,
        "status": research.status.value,
        "directory_path": research.directory_path,
        "report_path": research.report_path,
        "scratchpad_path": research.scratchpad_path,
        "references_dir": str(references_dir),
        "references_count": ref_count,
        "report_lines": len(report_content.splitlines()),
        "scratchpad_lines": len(scratchpad_content.splitlines()),
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Research session: {research.id} - {research.title}")
        print(f"  Status: {research.status.value}")
        print(f"  Query: {research.query[:100]}...")
        print(f"  Directory: {research.directory_path}")
        print(f"  Report: {result['report_lines']} lines")
        print(f"  Scratchpad: {result['scratchpad_lines']} lines")
        print(f"  References: {ref_count} files")
        print()
        print("To resume, use the deep-research subagent with:")
        print('  Task(subagent_type="deep-research", prompt="""')
        print(f"  Resume research: {research.directory_path}")
        print(f"  Original query: {research.query}")
        print('  """)')

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Deep Research CLI - Initialize and manage deep research sessions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s init --title "Cost Analysis" --name "cost_analysis" --query "What are costs?"
  %(prog)s list
  %(prog)s finalize --id "2511-xxxxx" --summary "Key findings..."

For programmatic usage, add --json flag for JSON output.
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # init command
    init_parser = subparsers.add_parser("init", help="Initialize a new deep research")
    init_parser.add_argument("--title", "-t", required=True, help="Research title")
    init_parser.add_argument(
        "--name",
        "-n",
        required=True,
        help="Semantic name with underscores (e.g., magnesium_forms_sleep)",
    )
    init_parser.add_argument("--query", "-q", required=True, help="Research question/problem")
    init_parser.add_argument("--context", "-c", required=True, help="Background context")
    init_parser.add_argument("--why", "-w", help="Provenance: why this research now")
    init_parser.add_argument("--goal-id", help="Related goal ID")
    init_parser.add_argument("--proposal-id", help="Related proposal ID")
    init_parser.add_argument("--brainstorm-id", help="Related brainstorm ID")
    init_parser.add_argument("--tags", help="Comma-separated tags")
    init_parser.add_argument(
        "--json", action="store_true", help="Output JSON for agent consumption"
    )

    # list command
    list_parser = subparsers.add_parser("list", help="List deep research sessions")
    list_parser.add_argument("--json", action="store_true", help="Output JSON")

    # finalize command
    finalize_parser = subparsers.add_parser("finalize", help="Finalize a research session")
    finalize_parser.add_argument("--id", required=True, help="Research ID")
    finalize_parser.add_argument("--summary", "-s", required=True, help="Final summary")
    finalize_parser.add_argument("--findings", "-f", help="Key findings separated by |")
    finalize_parser.add_argument("--tags", help="Update tags (comma-separated)")
    finalize_parser.add_argument("--json", action="store_true", help="Output JSON")

    # resume command
    resume_parser = subparsers.add_parser(
        "resume", help="Get info for resuming an existing research session"
    )
    resume_parser.add_argument(
        "id_or_dir", help="Research ID or directory path (partial match supported)"
    )
    resume_parser.add_argument("--json", action="store_true", help="Output JSON")

    args = parser.parse_args()

    if args.command == "init":
        init_research(args)
    elif args.command == "list":
        list_research(args)
    elif args.command == "finalize":
        finalize_research(args)
    elif args.command == "resume":
        resume_research(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
