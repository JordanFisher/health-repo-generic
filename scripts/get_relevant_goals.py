#!/usr/bin/env python3
"""Get relevant goals subagent - find goals most relevant to a context.

Uses the Anthropic API to identify which goals are most relevant or important
given an optional context. Can be used to prioritize work or find related goals.

Usage:
    uv run python scripts/get_relevant_goals.py
    uv run python scripts/get_relevant_goals.py --context "cardiovascular risk reduction"
    uv run python scripts/get_relevant_goals.py --context "supplement interactions" --limit 5
"""

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))

REPO_ROOT = Path(__file__).parent.parent


def load_all_goals() -> list[dict]:
    """Load all goals from agent-state."""
    goals_file = REPO_ROOT / "agent-state/goals/top-level.yaml"
    if not goals_file.exists():
        return []

    with open(goals_file) as f:
        data = yaml.safe_load(f)
    return data if data else []


def format_goals_for_prompt(goals: list[dict]) -> str:
    """Format all goals into a numbered list for the prompt."""
    lines = []
    for i, goal in enumerate(goals, 1):
        goal_id = goal.get("id", f"unknown-{i}")
        title = goal.get("title", "")
        description = goal.get("description", "")
        status = goal.get("status", "unknown")
        priority = goal.get("priority", "?")
        tags = ", ".join(goal.get("tags", []))
        parent_id = goal.get("parent_id", "")

        lines.append(f"[{i}] ID: {goal_id}")
        lines.append(f"    Title: {title}")
        lines.append(f"    Description: {description}")
        lines.append(f"    Status: {status}")
        lines.append(f"    Priority: {priority}")
        lines.append(f"    Tags: {tags}")
        if parent_id:
            lines.append(f"    Parent: {parent_id}")
        lines.append("")

    return "\n".join(lines)


def call_claude_for_relevant_goals(
    context: str | None,
    formatted_goals: str,
    limit: int = 10,
) -> list[dict]:
    """
    Use Anthropic API to identify which goals are most relevant.

    Returns: List of dicts with 'index' and 'reason' for relevant goals.
    """
    import anthropic

    if context:
        context_section = f"""## Context
You are helping identify which goals are most relevant to this context:
{context}

Consider:
- Direct relevance to the context
- Goals that would need to be achieved first (dependencies)
- Goals that would benefit from the same work
"""
    else:
        context_section = """## Task
Review all goals and identify which are most important or urgent.

Consider:
- Priority level
- Status (active goals over completed)
- Dependencies and blocking relationships
- Overall strategic importance
"""

    prompt = f"""You are helping prioritize and identify relevant goals.

{context_section}

## Available Goals
Below is a numbered list of all goals in the system.

{formatted_goals}

## Your Task
Select up to {limit} goals that are most relevant (if context given) or most important (if no context).
For each selected goal, briefly explain why it's relevant/important.

Respond with a JSON array of objects, each with:
- "index": the goal number (1-indexed)
- "reason": brief explanation (1 sentence)

Order by relevance/importance (most relevant first).
If no goals are relevant, respond with an empty array: []

Example response:
[
  {{"index": 3, "reason": "Directly addresses the primary cardiovascular goal"}},
  {{"index": 1, "reason": "Foundational goal that enables other work"}}
]

Your response (JSON array only):"""

    from lib.api_config import get_model_config

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=get_model_config("fast_claude").model,
        max_tokens=4096,
        system="You are a helpful assistant that prioritizes goals. Respond only with JSON arrays.",
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.content[0].text

    # Parse the response - extract JSON array
    match = re.search(r"\[[\s\S]*?\]", response_text)
    if match:
        response_text = match.group(0)

    try:
        results = json.loads(response_text)
        if isinstance(results, list):
            return [
                {"index": int(r["index"]), "reason": str(r.get("reason", ""))}
                for r in results
                if isinstance(r, dict) and "index" in r
            ]
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        print(f"Warning: Could not parse response: {e}", file=sys.stderr)
        return []

    return []


def get_relevant_goals(
    context: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """
    Get the most relevant goals.

    Args:
        context: Optional context to filter by relevance
        limit: Maximum number of goals to return

    Returns:
        List of dicts with 'goal' and 'reason' for each relevant goal
    """
    goals = load_all_goals()

    if not goals:
        return []

    formatted = format_goals_for_prompt(goals)
    relevant = call_claude_for_relevant_goals(context, formatted, limit)

    # Map indices back to goals
    results = []
    for item in relevant:
        idx = item["index"]
        if 1 <= idx <= len(goals):
            results.append(
                {
                    "goal": goals[idx - 1],
                    "reason": item["reason"],
                }
            )

    return results


def get_relevant_goals_sync(
    context: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """Synchronous wrapper for get_relevant_goals (kept for API compatibility)."""
    return get_relevant_goals(context, limit)


def format_result(result: dict, verbose: bool = False) -> str:
    """Format a goal result for display."""
    goal = result["goal"]
    reason = result["reason"]

    lines = [f"[{goal.get('id', '?')}] {goal.get('title', '')}"]
    lines.append(f"  Reason: {reason}")

    if verbose:
        lines.append(f"  Description: {goal.get('description', '')}")
        lines.append(f"  Status: {goal.get('status', '?')}")
        lines.append(f"  Priority: {goal.get('priority', '?')}")
        lines.append(f"  Tags: {', '.join(goal.get('tags', []))}")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Find the most relevant or important goals using Claude"
    )
    parser.add_argument(
        "--context",
        "-c",
        help="Optional context to filter by relevance (e.g., 'process design')",
    )
    parser.add_argument(
        "--limit",
        "-l",
        type=int,
        default=10,
        help="Maximum number of goals to return (default: 10)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Show full goal details",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )

    args = parser.parse_args()

    results = get_relevant_goals_sync(
        context=args.context,
        limit=args.limit,
    )

    if args.json:
        print(json.dumps(results, indent=2, default=str))
    else:
        if not results:
            print("No goals found.")
            return

        header = "Most relevant goals" if args.context else "Most important goals"
        if args.context:
            header += f" for: {args.context}"

        print(f"\n{header}\n{'=' * len(header)}\n")
        for i, result in enumerate(results, 1):
            print(f"{i}. {format_result(result, args.verbose)}")
            print()


if __name__ == "__main__":
    main()
