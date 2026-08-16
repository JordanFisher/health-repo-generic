#!/usr/bin/env python3
"""Local search subagent - find relevant items across the knowledge base.

Uses the Anthropic API to semantically search across proposals, brainstorms,
goals, insights, questions, and deep research based on a natural language query
and optional filters.

Usage:
    uv run python scripts/local_search.py --query "lipid lowering strategies"
    uv run python scripts/local_search.py --query "sleep" --tags "sleep,lifestyle"
    uv run python scripts/local_search.py --query "magnesium" --tags "sleep" --tag-mode or
    uv run python scripts/local_search.py --tags "proposal" --tag-mode and

    # Search specific types only
    uv run python scripts/local_search.py --query "e-beam" --types questions
    uv run python scripts/local_search.py --query "magnesium" --types proposals,brainstorms
    uv run python scripts/local_search.py --query "vacuum chambers" --types deep_research

Tag filtering:
    --tags: Comma-separated list of tags to filter by
    --tag-mode: "and" (all tags required) or "or" (any tag matches), default "or"

Type filtering:
    --types: Comma-separated list of types to search
             (goals, insights, proposals, brainstorms, questions, deep_research)
             Default: all types
"""

import argparse
import json
import re
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.api_config import get_model_config  # noqa: E402

REPO_ROOT = Path(__file__).parent.parent
DEFAULT_MODEL = get_model_config("primary").model

# Load environment variables from .env file
load_dotenv(REPO_ROOT / ".env")


def load_goals() -> list[dict]:
    """Load all goals from agent-state."""
    goals_file = REPO_ROOT / "agent-state/goals/top-level.yaml"
    if not goals_file.exists():
        return []

    with open(goals_file) as f:
        data = yaml.safe_load(f)
    return data if data else []


def load_insights() -> list[dict]:
    """Load all insights from the log file."""
    insights_file = REPO_ROOT / "agent-state/insights/log.jsonl"
    if not insights_file.exists():
        return []

    insights = []
    with open(insights_file) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    insights.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return insights


def load_questions() -> list[dict]:
    """Load all questions from agent-state."""
    questions_file = REPO_ROOT / "agent-state/questions/open.yaml"
    if not questions_file.exists():
        return []

    with open(questions_file) as f:
        data = yaml.safe_load(f)
    return data if data else []


def load_proposals() -> list[dict]:
    """Load all proposals with their metadata."""
    proposals_dir = REPO_ROOT / "proposals"
    if not proposals_dir.exists():
        return []

    proposals = []
    for proposal_dir in proposals_dir.iterdir():
        if not proposal_dir.is_dir():
            continue

        meta_file = proposal_dir / "proposal.meta.yaml"
        if not meta_file.exists():
            continue

        with open(meta_file) as f:
            meta = yaml.safe_load(f)

        proposals.append(
            {
                "id": proposal_dir.name.split("-")[0] + "-" + proposal_dir.name.split("-")[1]
                if "-" in proposal_dir.name
                else proposal_dir.name,
                "path": str(proposal_dir / "proposal.md"),
                "dir_name": proposal_dir.name,
                "type": "proposal",
                "summary": meta.get("summary", ""),
                "search_index": meta.get("search_index", []),
                "tags": meta.get("tags", []),
            }
        )

    return proposals


def load_brainstorms() -> list[dict]:
    """Load all brainstorms with their metadata."""
    brainstorms_dir = REPO_ROOT / "brainstorms"
    if not brainstorms_dir.exists():
        return []

    brainstorms = []
    for brainstorm_dir in brainstorms_dir.iterdir():
        if not brainstorm_dir.is_dir():
            continue

        meta_file = brainstorm_dir / "README.meta.yaml"
        if not meta_file.exists():
            continue

        with open(meta_file) as f:
            meta = yaml.safe_load(f)

        brainstorms.append(
            {
                "id": brainstorm_dir.name.split("-")[0] + "-" + brainstorm_dir.name.split("-")[1]
                if "-" in brainstorm_dir.name
                else brainstorm_dir.name,
                "path": str(brainstorm_dir / "README.md"),
                "dir_name": brainstorm_dir.name,
                "type": "brainstorm",
                "summary": meta.get("summary", ""),
                "search_index": meta.get("search_index", []),
                "tags": meta.get("tags", []),
            }
        )

    return brainstorms


def load_deep_research() -> list[dict]:
    """Load all deep research sessions with their metadata."""
    research_dir = REPO_ROOT / "deep-research"
    if not research_dir.exists():
        return []

    research_items = []
    for item_dir in research_dir.iterdir():
        if not item_dir.is_dir():
            continue

        meta_file = item_dir / "report.meta.yaml"
        if not meta_file.exists():
            continue

        with open(meta_file) as f:
            meta = yaml.safe_load(f)

        # Also try to get summary from the entity log for richer info
        summary = meta.get("summary", "")

        research_items.append(
            {
                "id": item_dir.name.split("-")[0] + "-" + item_dir.name.split("-")[1]
                if "-" in item_dir.name
                else item_dir.name,
                "path": str(item_dir / "report.md"),
                "dir_name": item_dir.name,
                "type": "deep_research",
                "summary": summary,
                "search_index": meta.get("search_index", []),
                "tags": meta.get("tags", []),
            }
        )

    return research_items


def load_images() -> list[dict]:
    """Load all tracked images from the images log."""
    images_file = REPO_ROOT / "agent-state/images/log.jsonl"
    if not images_file.exists():
        return []

    images = []
    with open(images_file) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    img = json.loads(line)
                    # Ensure consistent format
                    images.append(
                        {
                            "id": img.get("id", ""),
                            "path": img.get("path", ""),
                            "description": img.get("description", ""),
                            "source_url": img.get("source_url", ""),
                            "tags": img.get("tags", []),
                            "type": "image",
                        }
                    )
                except json.JSONDecodeError:
                    continue
    return images


def load_running_notes() -> list[dict]:
    """Load all running notes with their current state."""
    notes_dir = REPO_ROOT / "running-notes"
    if not notes_dir.exists():
        return []

    running_notes = []
    for note_dir in notes_dir.iterdir():
        if not note_dir.is_dir():
            continue

        current_state = note_dir / "current_state.md"
        if not current_state.exists():
            continue

        # Extract ID and name from directory name (e.g., 2512-00002-cardiovascular)
        parts = note_dir.name.split("-", 2)
        note_id = f"{parts[0]}-{parts[1]}" if len(parts) >= 2 else note_dir.name
        topic_name = parts[2] if len(parts) >= 3 else note_dir.name

        # Read current state for summary
        content = current_state.read_text()
        # Get first ~500 chars as summary
        summary = content[:500].replace("\n", " ").strip()
        if len(content) > 500:
            summary += "..."

        # Also check for user_observations.md
        observations_path = note_dir / "user_observations.md"
        has_observations = observations_path.exists()

        running_notes.append(
            {
                "id": note_id,
                "path": str(current_state),
                "dir_name": note_dir.name,
                "topic": topic_name,
                "type": "running_note",
                "summary": summary,
                "search_index": [topic_name, topic_name.replace("_", " ")],
                "tags": [topic_name],
                "has_observations": has_observations,
            }
        )

    return running_notes


def filter_by_tags(
    items: list[dict],
    tags: list[str],
    mode: str = "or",
) -> list[dict]:
    """
    Filter items by tags.

    Args:
        items: List of items with 'tags' field
        tags: Tags to filter by
        mode: "and" (all tags required) or "or" (any tag matches)

    Returns:
        Filtered list of items
    """
    if not tags:
        return items

    tags_lower = [t.lower() for t in tags]

    def matches(item: dict) -> bool:
        item_tags = [t.lower() for t in item.get("tags", [])]
        if mode == "and":
            return all(t in item_tags for t in tags_lower)
        else:  # or
            return any(t in item_tags for t in tags_lower)

    return [item for item in items if matches(item)]


def format_items_for_prompt(
    goals: list[dict],
    insights: list[dict],
    proposals: list[dict],
    brainstorms: list[dict],
    questions: list[dict] | None = None,
    deep_research: list[dict] | None = None,
    images: list[dict] | None = None,
    running_notes: list[dict] | None = None,
) -> tuple[str, int]:
    """Format all items into a structured list for the prompt."""
    lines = []
    item_num = 0
    questions = questions or []
    deep_research = deep_research or []
    images = images or []
    running_notes = running_notes or []

    # Goals
    if goals:
        lines.append("## Goals")
        for goal in goals:
            item_num += 1
            goal_id = goal.get("id", f"unknown-{item_num}")
            title = goal.get("title", "")
            description = goal.get("description", "")
            tags = ", ".join(goal.get("tags", []))
            status = goal.get("status", "unknown")

            lines.append(f"[{item_num}] ID: {goal_id} | Type: goal")
            lines.append(f"    Title: {title}")
            lines.append(f"    Description: {description}")
            lines.append(f"    Tags: {tags}")
            lines.append(f"    Status: {status}")
            lines.append("")

    # Insights
    if insights:
        lines.append("## Insights")
        for insight in insights:
            item_num += 1
            insight_id = insight.get("id", f"unknown-{item_num}")
            content = insight.get("content", "").replace("\n", " ")
            tags = ", ".join(insight.get("tags", []))
            confidence = insight.get("confidence", "?")

            lines.append(f"[{item_num}] ID: {insight_id} | Type: insight")
            lines.append(f"    Content: {content}")
            lines.append(f"    Tags: {tags}")
            lines.append(f"    Confidence: {confidence}")
            lines.append("")

    # Proposals
    if proposals:
        lines.append("## Proposals")
        for proposal in proposals:
            item_num += 1
            prop_id = proposal.get("id", f"unknown-{item_num}")
            path = proposal.get("path", "")
            summary = proposal.get("summary", "")
            search_index = ", ".join(proposal.get("search_index", []))
            tags = ", ".join(proposal.get("tags", []))

            lines.append(f"[{item_num}] ID: {prop_id} | Type: proposal")
            lines.append(f"    Path: {path}")
            lines.append(f"    Summary: {summary}")
            lines.append(f"    Search terms: {search_index}")
            lines.append(f"    Tags: {tags}")
            lines.append("")

    # Brainstorms
    if brainstorms:
        lines.append("## Brainstorms")
        for brainstorm in brainstorms:
            item_num += 1
            bs_id = brainstorm.get("id", f"unknown-{item_num}")
            path = brainstorm.get("path", "")
            summary = brainstorm.get("summary", "")
            search_index = ", ".join(brainstorm.get("search_index", []))
            tags = ", ".join(brainstorm.get("tags", []))

            lines.append(f"[{item_num}] ID: {bs_id} | Type: brainstorm")
            lines.append(f"    Path: {path}")
            lines.append(f"    Summary: {summary}")
            lines.append(f"    Search terms: {search_index}")
            lines.append(f"    Tags: {tags}")
            lines.append("")

    # Questions
    if questions:
        lines.append("## Questions")
        for question in questions:
            item_num += 1
            q_id = question.get("id", f"unknown-{item_num}")
            q_text = question.get("question", "")
            priority = question.get("priority", "?")
            status = question.get("status", "unknown")
            tags = ", ".join(question.get("tags", []))

            lines.append(f"[{item_num}] ID: {q_id} | Type: question")
            lines.append(f"    Question: {q_text}")
            lines.append(f"    Priority: {priority}")
            lines.append(f"    Status: {status}")
            lines.append(f"    Tags: {tags}")
            lines.append("")

    # Deep Research
    if deep_research:
        lines.append("## Deep Research")
        for research in deep_research:
            item_num += 1
            r_id = research.get("id", f"unknown-{item_num}")
            path = research.get("path", "")
            summary = research.get("summary", "")
            search_index = ", ".join(research.get("search_index", []))
            tags = ", ".join(research.get("tags", []))

            lines.append(f"[{item_num}] ID: {r_id} | Type: deep_research")
            lines.append(f"    Path: {path}")
            lines.append(f"    Summary: {summary}")
            lines.append(f"    Search terms: {search_index}")
            lines.append(f"    Tags: {tags}")
            lines.append("")

    # Images
    if images:
        lines.append("## Images")
        for image in images:
            item_num += 1
            img_id = image.get("id", f"unknown-{item_num}")
            path = image.get("path", "")
            description = image.get("description", "")
            source_url = image.get("source_url", "")
            tags = ", ".join(image.get("tags", []))

            lines.append(f"[{item_num}] ID: {img_id} | Type: image")
            lines.append(f"    Path: {path}")
            lines.append(f"    Description: {description}")
            if source_url:
                lines.append(f"    Source: {source_url}")
            lines.append(f"    Tags: {tags}")
            lines.append("")

    # Running Notes
    if running_notes:
        lines.append("## Running Notes")
        for note in running_notes:
            item_num += 1
            note_id = note.get("id", f"unknown-{item_num}")
            path = note.get("path", "")
            topic = note.get("topic", "")
            summary = note.get("summary", "")
            tags = ", ".join(note.get("tags", []))

            lines.append(f"[{item_num}] ID: {note_id} | Type: running_note")
            lines.append(f"    Topic: {topic}")
            lines.append(f"    Path: {path}")
            lines.append(f"    Summary: {summary}")
            lines.append(f"    Tags: {tags}")
            lines.append("")

    return "\n".join(lines), item_num


def build_item_index(
    goals: list[dict],
    insights: list[dict],
    proposals: list[dict],
    brainstorms: list[dict],
    questions: list[dict] | None = None,
    deep_research: list[dict] | None = None,
    images: list[dict] | None = None,
    running_notes: list[dict] | None = None,
) -> dict[int, dict]:
    """Build a mapping from item number to item data."""
    index = {}
    item_num = 0
    questions = questions or []
    deep_research = deep_research or []
    images = images or []
    running_notes = running_notes or []

    for goal in goals:
        item_num += 1
        index[item_num] = {"type": "goal", "data": goal}

    for insight in insights:
        item_num += 1
        index[item_num] = {"type": "insight", "data": insight}

    for proposal in proposals:
        item_num += 1
        index[item_num] = {"type": "proposal", "data": proposal}

    for brainstorm in brainstorms:
        item_num += 1
        index[item_num] = {"type": "brainstorm", "data": brainstorm}

    for question in questions:
        item_num += 1
        index[item_num] = {"type": "question", "data": question}

    for research in deep_research:
        item_num += 1
        index[item_num] = {"type": "deep_research", "data": research}

    for image in images:
        item_num += 1
        index[item_num] = {"type": "image", "data": image}

    for note in running_notes:
        item_num += 1
        index[item_num] = {"type": "running_note", "data": note}

    return index


def call_claude_for_search(
    query: str,
    formatted_items: str,
    limit: int = 10,
) -> list[dict]:
    """
    Use Anthropic API to identify which items are relevant to the query.

    Returns: List of dicts with item number, name, overview, and relevance reason.
    """
    import anthropic

    prompt = f"""You are helping search a knowledge base for relevant information.

## Search Query
{query}

## Available Items
Below is a numbered list of all items in the knowledge base (goals, insights, proposals, brainstorms, questions).
Review them and identify which ones are most relevant to the search query.

{formatted_items}

## Your Task
Select up to {limit} items that are most relevant to the search query.
Consider:
- Direct topic match (same subject matter)
- Related concepts (similar problems or domains)
- Useful context (background information that would help)

For each relevant item, provide:
1. **item**: The item number (1-indexed)
2. **name**: A short name/title for the item
3. **overview**: 1-2 sentence summary of what this item contains
4. **relevance**: How specifically this item helps with the query - if the query is a question, explain what insight or answer this item provides

Respond with ONLY a JSON array. Order by relevance (most relevant first).
If no items are relevant, respond with an empty array: []

Example response:
[
  {{"item": 3, "name": "Cardiovascular Optimization Proposal", "overview": "Detailed proposal for a lipid reduction strategy.", "relevance": "Directly addresses cardiovascular risk - proposes specific intervention with evidence levels analyzed."}},
  {{"item": 7, "name": "Supplement Timing Analysis", "overview": "Brainstorm exploring optimal timing for supplement absorption.", "relevance": "Contains relevant absorption data that could inform supplement stack timing."}}
]

Your response (JSON array only):"""

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=DEFAULT_MODEL,
        max_tokens=4096,
        system="You are a helpful assistant that searches a knowledge base. Respond only with valid JSON.",
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = response.content[0].text

    # Parse the response - extract JSON array
    match = re.search(r"\[.*\]", response_text, re.DOTALL)
    if match:
        response_text = match.group(0)

    try:
        results = json.loads(response_text)
        if isinstance(results, list):
            return results
    except json.JSONDecodeError:
        print(f"Warning: Could not parse response: {response_text}", file=sys.stderr)
        return []

    return []


ALL_TYPES = [
    "goals",
    "insights",
    "proposals",
    "brainstorms",
    "questions",
    "deep_research",
    "images",
    "running_notes",
]


def _normalize_type(t: str) -> str:
    """Normalize type name to plural form used internally."""
    t = t.lower().strip()
    # Handle special cases
    if t in ("deep_research", "deep_researchs", "deepresearch", "research"):
        return "deep_research"
    if t in ("image", "images"):
        return "images"
    if t in ("running_note", "running_notes", "runningnotes", "notes"):
        return "running_notes"
    # Standard pluralization
    return t.rstrip("s") + "s"


def local_search(
    query: str | None = None,
    tags: list[str] | None = None,
    tag_mode: str = "or",
    limit: int = 10,
    types: list[str] | None = None,
    debug: bool = False,
) -> list[dict]:
    """
    Search the local knowledge base.

    Args:
        query: Natural language search query
        tags: Tags to filter by
        tag_mode: "and" or "or" for tag filtering
        limit: Maximum number of results
        types: List of types to search (goals, insights, proposals, brainstorms,
               questions, deep_research, images). Default: all types
        debug: Print progress messages

    Returns:
        List of relevant items with their data
    """
    if debug:
        print("[DEBUG] Starting local_search...", file=sys.stderr)

    # Normalize types
    if types is None:
        types = ALL_TYPES
    else:
        types = [_normalize_type(t) for t in types]

    if debug:
        print(f"[DEBUG] Loading types: {types}", file=sys.stderr)

    # Load items based on requested types
    goals = load_goals() if "goals" in types else []
    if debug:
        print(f"[DEBUG] Loaded {len(goals)} goals", file=sys.stderr)
    insights = load_insights() if "insights" in types else []
    if debug:
        print(f"[DEBUG] Loaded {len(insights)} insights", file=sys.stderr)
    proposals = load_proposals() if "proposals" in types else []
    if debug:
        print(f"[DEBUG] Loaded {len(proposals)} proposals", file=sys.stderr)
    brainstorms = load_brainstorms() if "brainstorms" in types else []
    if debug:
        print(f"[DEBUG] Loaded {len(brainstorms)} brainstorms", file=sys.stderr)
    questions = load_questions() if "questions" in types else []
    if debug:
        print(f"[DEBUG] Loaded {len(questions)} questions", file=sys.stderr)
    deep_research = load_deep_research() if "deep_research" in types else []
    if debug:
        print(f"[DEBUG] Loaded {len(deep_research)} deep_research", file=sys.stderr)
    images = load_images() if "images" in types else []
    if debug:
        print(f"[DEBUG] Loaded {len(images)} images", file=sys.stderr)
    running_notes = load_running_notes() if "running_notes" in types else []
    if debug:
        print(f"[DEBUG] Loaded {len(running_notes)} running_notes", file=sys.stderr)

    # Filter by tags if provided
    if tags:
        goals = filter_by_tags(goals, tags, tag_mode)
        insights = filter_by_tags(insights, tags, tag_mode)
        proposals = filter_by_tags(proposals, tags, tag_mode)
        brainstorms = filter_by_tags(brainstorms, tags, tag_mode)
        questions = filter_by_tags(questions, tags, tag_mode)
        deep_research = filter_by_tags(deep_research, tags, tag_mode)
        images = filter_by_tags(images, tags, tag_mode)
        running_notes = filter_by_tags(running_notes, tags, tag_mode)

    # If no query, just return tag-filtered results
    if not query:
        results = []
        for goal in goals[:limit]:
            results.append({"type": "goal", "data": goal})
        for insight in insights[: limit - len(results)]:
            results.append({"type": "insight", "data": insight})
        for proposal in proposals[: limit - len(results)]:
            results.append({"type": "proposal", "data": proposal})
        for brainstorm in brainstorms[: limit - len(results)]:
            results.append({"type": "brainstorm", "data": brainstorm})
        for question in questions[: limit - len(results)]:
            results.append({"type": "question", "data": question})
        for research in deep_research[: limit - len(results)]:
            results.append({"type": "deep_research", "data": research})
        for image in images[: limit - len(results)]:
            results.append({"type": "image", "data": image})
        for note in running_notes[: limit - len(results)]:
            results.append({"type": "running_note", "data": note})
        return results[:limit]

    # Format for prompt
    formatted, total_items = format_items_for_prompt(
        goals, insights, proposals, brainstorms, questions, deep_research, images, running_notes
    )

    if total_items == 0:
        return []

    # Build index for lookup
    item_index = build_item_index(
        goals, insights, proposals, brainstorms, questions, deep_research, images, running_notes
    )

    if debug:
        print(f"[DEBUG] Calling Claude API with {total_items} items...", file=sys.stderr)

    # Call Claude to find relevant items (returns rich results)
    search_results = call_claude_for_search(query, formatted, limit)

    if debug:
        print(f"[DEBUG] Claude returned {len(search_results)} results", file=sys.stderr)

    # Build results by merging Claude's analysis with item data
    results = []
    for result in search_results:
        idx = result.get("item")
        if idx and idx in item_index:
            item = item_index[idx].copy()
            # Add the search metadata from Claude
            item["name"] = result.get("name", "")
            item["overview"] = result.get("overview", "")
            item["relevance"] = result.get("relevance", "")
            results.append(item)

    return results


def local_search_sync(
    query: str | None = None,
    tags: list[str] | None = None,
    tag_mode: str = "or",
    limit: int = 10,
    types: list[str] | None = None,
    debug: bool = False,
) -> list[dict]:
    """Synchronous wrapper for local_search (kept for API compatibility)."""
    return local_search(query, tags, tag_mode, limit, types, debug)


def format_result(result: dict, verbose: bool = False) -> str:
    """Format a search result for display."""
    item_type = result["type"]
    data = result["data"]

    # Get the search metadata (name, overview, relevance) if available
    name = result.get("name", "")
    overview = result.get("overview", "")
    relevance = result.get("relevance", "")

    if item_type == "goal":
        title = name or data.get("title", "")
        lines = [f"[GOAL] {data.get('id', '?')}: {title}"]
        if overview:
            lines.append(f"  Overview: {overview}")
        elif data.get("description"):
            lines.append(f"  {data.get('description', '')}")
        if relevance:
            lines.append(f"  → {relevance}")
        if verbose:
            lines.append(f"  Tags: {', '.join(data.get('tags', []))}")
            lines.append(f"  Status: {data.get('status', '?')}")

    elif item_type == "insight":
        title = name or data.get("id", "?")
        lines = [f"[INSIGHT] {data.get('id', '?')}: {title}"]
        if overview:
            lines.append(f"  Overview: {overview}")
        else:
            content = data.get("content", "")
            if not verbose and len(content) > 150:
                content = content[:150] + "..."
            lines.append(f"  {content}")
        if relevance:
            lines.append(f"  → {relevance}")
        if verbose:
            lines.append(f"  Tags: {', '.join(data.get('tags', []))}")
            lines.append(f"  Confidence: {data.get('confidence', '?')}")

    elif item_type == "proposal":
        title = name or data.get("path", "")
        lines = [f"[PROPOSAL] {data.get('id', '?')}: {title}"]
        lines.append(f"  Path: {data.get('path', '')}")
        if overview:
            lines.append(f"  Overview: {overview}")
        else:
            summary = data.get("summary", "")
            if not verbose and len(summary) > 150:
                summary = summary[:150] + "..."
            if summary:
                lines.append(f"  {summary}")
        if relevance:
            lines.append(f"  → {relevance}")
        if verbose:
            lines.append(f"  Tags: {', '.join(data.get('tags', []))}")

    elif item_type == "brainstorm":
        title = name or data.get("path", "")
        lines = [f"[BRAINSTORM] {data.get('id', '?')}: {title}"]
        lines.append(f"  Path: {data.get('path', '')}")
        if overview:
            lines.append(f"  Overview: {overview}")
        else:
            summary = data.get("summary", "")
            if not verbose and len(summary) > 150:
                summary = summary[:150] + "..."
            if summary:
                lines.append(f"  {summary}")
        if relevance:
            lines.append(f"  → {relevance}")
        if verbose:
            lines.append(f"  Tags: {', '.join(data.get('tags', []))}")

    elif item_type == "question":
        title = name or data.get("question", "")
        lines = [f"[QUESTION] {data.get('id', '?')}: {title}"]
        if overview:
            lines.append(f"  Overview: {overview}")
        else:
            q_text = data.get("question", "")
            if not verbose and len(q_text) > 150:
                q_text = q_text[:150] + "..."
            if q_text and q_text != title:
                lines.append(f"  {q_text}")
        if relevance:
            lines.append(f"  → {relevance}")
        if verbose:
            lines.append(f"  Priority: {data.get('priority', '?')}")
            lines.append(f"  Status: {data.get('status', '?')}")
            lines.append(f"  Tags: {', '.join(data.get('tags', []))}")

    elif item_type == "deep_research":
        title = name or data.get("path", "")
        lines = [f"[DEEP RESEARCH] {data.get('id', '?')}: {title}"]
        lines.append(f"  Path: {data.get('path', '')}")
        if overview:
            lines.append(f"  Overview: {overview}")
        else:
            summary = data.get("summary", "")
            if not verbose and len(summary) > 150:
                summary = summary[:150] + "..."
            if summary:
                lines.append(f"  {summary}")
        if relevance:
            lines.append(f"  → {relevance}")
        if verbose:
            lines.append(f"  Tags: {', '.join(data.get('tags', []))}")

    elif item_type == "image":
        title = name or data.get("description", "")[:50]
        lines = [f"[IMAGE] {data.get('id', '?')}: {title}"]
        lines.append(f"  Path: {data.get('path', '')}")
        if overview:
            lines.append(f"  Overview: {overview}")
        else:
            desc = data.get("description", "")
            if not verbose and len(desc) > 150:
                desc = desc[:150] + "..."
            if desc:
                lines.append(f"  {desc}")
        if relevance:
            lines.append(f"  → {relevance}")
        if data.get("source_url"):
            lines.append(f"  Source: {data.get('source_url', '')}")
        if verbose:
            lines.append(f"  Tags: {', '.join(data.get('tags', []))}")

    elif item_type == "running_note":
        title = name or data.get("topic", "")
        lines = [f"[RUNNING NOTE] {data.get('id', '?')}: {title}"]
        lines.append(f"  Path: {data.get('path', '')}")
        if overview:
            lines.append(f"  Overview: {overview}")
        else:
            summary = data.get("summary", "")
            if not verbose and len(summary) > 150:
                summary = summary[:150] + "..."
            if summary:
                lines.append(f"  {summary}")
        if relevance:
            lines.append(f"  → {relevance}")
        if verbose:
            lines.append(f"  Tags: {', '.join(data.get('tags', []))}")
            if data.get("has_observations"):
                lines.append("  Has user observations: Yes")

    else:
        lines = [f"[{item_type.upper()}] {data}"]

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Search the local knowledge base using Claude")
    parser.add_argument(
        "--query",
        "-q",
        help="Natural language search query",
    )
    parser.add_argument(
        "--tags",
        "-t",
        help="Comma-separated list of tags to filter by",
    )
    parser.add_argument(
        "--tag-mode",
        "-m",
        choices=["and", "or"],
        default="or",
        help="Tag filter mode: 'and' (all required) or 'or' (any matches)",
    )
    parser.add_argument(
        "--limit",
        "-l",
        type=int,
        default=10,
        help="Maximum number of results (default: 10)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Show full details",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )
    parser.add_argument(
        "--types",
        help="Comma-separated list of types to search (goals, insights, proposals, brainstorms, questions, deep_research, images, running_notes). Default: all",
    )
    parser.add_argument(
        "--debug",
        "-d",
        action="store_true",
        help="Print debug progress messages",
    )

    args = parser.parse_args()

    if not args.query and not args.tags:
        parser.error("At least one of --query or --tags is required")

    tags = [t.strip() for t in args.tags.split(",")] if args.tags else None
    types = [t.strip() for t in args.types.split(",")] if args.types else None

    results = local_search_sync(
        query=args.query,
        tags=tags,
        tag_mode=args.tag_mode,
        limit=args.limit,
        types=types,
        debug=args.debug,
    )

    if args.json:
        print(json.dumps(results, indent=2, default=str))
    else:
        if not results:
            print("No relevant items found.")
            return

        print(f"\nFound {len(results)} relevant items:\n")
        for i, result in enumerate(results, 1):
            print(f"{i}. {format_result(result, args.verbose)}")
            print()


if __name__ == "__main__":
    main()
