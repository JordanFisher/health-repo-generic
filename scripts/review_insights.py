#!/usr/bin/env python3
"""Review insights skill - find relevant prior insights for current work.

Uses the Anthropic API to semantically identify relevant insights from the
insight log based on the context of what you're working on.

Usage:
    uv run python scripts/review_insights.py --context "poor sleep despite good sleep hygiene"
    uv run python scripts/review_insights.py --context "magnesium timing" --limit 10
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

REPO_ROOT = Path(__file__).parent.parent
INSIGHTS_FILE = REPO_ROOT / "agent-state/insights/log.jsonl"


def load_all_insights() -> list[dict]:
    """Load all insights from the log file."""
    if not INSIGHTS_FILE.exists():
        return []

    insights = []
    with open(INSIGHTS_FILE) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    insights.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return insights


def format_insights_for_prompt(insights: list[dict]) -> str:
    """Format all insights into a numbered list for the prompt."""
    lines = []
    for i, insight in enumerate(insights, 1):
        content = insight.get("content", "").replace("\n", " ")
        tags = ", ".join(insight.get("tags", []))
        confidence = insight.get("confidence", "?")
        insight_id = insight.get("id", f"unknown-{i}")

        lines.append(f"[{i}] ID: {insight_id}")
        lines.append(f"    Content: {content}")
        lines.append(f"    Tags: {tags}")
        lines.append(f"    Confidence: {confidence}")
        lines.append("")

    return "\n".join(lines)


def call_claude_for_relevance(
    context: str,
    formatted_insights: str,
    limit: int = 10,
) -> list[int]:
    """
    Use Anthropic API to identify which insights are relevant to the context.

    Returns: List of 1-indexed insight numbers that are relevant.
    """
    import anthropic

    prompt = f"""You are helping identify relevant prior insights for a research task.

## Current Work Context
{context}

## Available Insights
Below is a numbered list of all insights we have captured from prior research.
Review them and identify which ones are relevant to the current context.

{formatted_insights}

## Your Task
Select up to {limit} insights that are most relevant to the current work context.
Consider:
- Direct topic overlap (same subject matter)
- Transferable knowledge (similar problems in different domains)
- Important constraints or considerations mentioned
- Related technical approaches or solutions

Respond with ONLY a JSON array of the insight numbers (1-indexed) that are relevant.
Order them by relevance (most relevant first).
If no insights are relevant, respond with an empty array: []

Example response: [3, 7, 12, 1, 15]

Your response (JSON array only):"""

    from lib.api_config import get_model_config

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=get_model_config("fast_claude").model,
        max_tokens=4096,
        system="You are a helpful assistant that identifies relevant insights. Respond only with JSON arrays.",
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.content[0].text

    # Parse the response - extract JSON array
    match = re.search(r"\[[\d,\s]*\]", response_text)
    if match:
        response_text = match.group(0)

    try:
        indices = json.loads(response_text)
        if isinstance(indices, list):
            return [int(i) for i in indices if isinstance(i, int | float)]
    except json.JSONDecodeError:
        print(f"Warning: Could not parse response: {response_text}", file=sys.stderr)
        return []

    return []


def find_relevant_insights(
    context: str,
    limit: int = 10,
) -> list[dict]:
    """
    Find insights relevant to the given context using Anthropic API.

    Args:
        context: Free-text description of what you're working on
        limit: Maximum number of insights to return

    Returns:
        List of relevant insights with added 'relevance_rank' field
    """
    all_insights = load_all_insights()

    if not all_insights:
        return []

    # Format insights for the prompt
    formatted = format_insights_for_prompt(all_insights)

    # Call Claude to get relevant indices
    relevant_indices = call_claude_for_relevance(context, formatted, limit)

    # Build result list
    results = []
    for rank, idx in enumerate(relevant_indices, 1):
        # Convert 1-indexed to 0-indexed
        if 1 <= idx <= len(all_insights):
            insight = all_insights[idx - 1].copy()
            insight["relevance_rank"] = rank
            results.append(insight)

    return results


# Alias for backward compatibility
find_relevant_insights_sync = find_relevant_insights


def format_insight(insight: dict, verbose: bool = False) -> str:
    """Format an insight for display."""
    lines = []

    content = insight.get("content", "")
    if not verbose and len(content) > 150:
        content = content[:150] + "..."

    rank = insight.get("relevance_rank", "?")
    lines.append(f"#{rank} [{insight['id']}] {content}")
    lines.append(f"    Tags: {', '.join(insight.get('tags', []))}")
    lines.append(f"    Confidence: {insight.get('confidence', '?')}")

    if verbose:
        if insight.get("related_goals"):
            lines.append(f"    Goals: {', '.join(insight['related_goals'])}")
        if insight.get("provenance"):
            prov = insight["provenance"]
            lines.append(f"    Source: {prov.get('context_summary', 'unknown')}")

    return "\n".join(lines)


def print_insights(
    insights: list[dict],
    context: str,
    verbose: bool = False,
) -> None:
    """Print insights in a formatted way."""
    title = f'Relevant Insights for: "{context}"'
    print(f"\n{title}")
    print("=" * len(title))
    print()

    if not insights:
        print("No relevant insights found.")
        print("Try broadening your context description or using different keywords.")
        return

    for insight in insights:
        print(format_insight(insight, verbose))
        print()

    print(f"Total: {len(insights)} relevant insights found")


def main():
    parser = argparse.ArgumentParser(
        description="Find relevant prior insights for current work using Claude Agent SDK"
    )
    parser.add_argument(
        "--context",
        "-c",
        required=True,
        help="Free-text description of what you're working on",
    )
    parser.add_argument(
        "--limit",
        "-l",
        type=int,
        default=10,
        help="Maximum number of insights to return (default: 10)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Show full insight content and metadata",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )

    args = parser.parse_args()

    insights = find_relevant_insights_sync(
        context=args.context,
        limit=args.limit,
    )

    if args.json:
        print(json.dumps(insights, indent=2, default=str))
    else:
        print_insights(insights, args.context, args.verbose)


if __name__ == "__main__":
    main()
