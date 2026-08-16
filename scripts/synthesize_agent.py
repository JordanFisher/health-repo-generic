#!/usr/bin/env python3
"""Synthesize root CLAUDE.md from state files."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.auto_mode import get_agent_instructions, is_auto_mode
from lib.context_assembler import assemble_full, collect_docs, render_index
from lib.entities.goal import Goal, GoalStatus
from lib.entities.question import Question, QuestionStatus
from lib.entities.tag import Tag
from lib.storage.yaml_store import load_entities

REPO_ROOT = Path(__file__).parent.parent


def load_goals() -> list[Goal]:
    """Load all goals from top-level."""
    path = REPO_ROOT / "agent-state/goals/top-level.yaml"
    if not path.exists():
        return []
    return load_entities(path, Goal)


def load_tags() -> list[Tag]:
    """Load canonical tags."""
    path = REPO_ROOT / "agent-state/tags/canonical.yaml"
    if not path.exists():
        return []
    return load_entities(path, Tag)


def load_open_questions() -> list[Question]:
    """Load open questions, sorted by priority."""
    path = REPO_ROOT / "agent-state/questions/open.yaml"
    if not path.exists():
        return []
    questions = load_entities(path, Question)
    return sorted(
        [q for q in questions if q.status == QuestionStatus.OPEN], key=lambda q: q.priority
    )


def format_goal_tree(goals: list[Goal], parent_id: str | None = None, indent: int = 0) -> str:
    """Format goals as indented tree."""
    lines = []
    children = [g for g in goals if g.parent_id == parent_id]
    children.sort(key=lambda g: g.priority)

    for goal in children:
        status_icon = {
            GoalStatus.ACTIVE: "",
            GoalStatus.PAUSED: "[PAUSED] ",
            GoalStatus.COMPLETED: "[DONE] ",
            GoalStatus.BLOCKED: "[BLOCKED] ",
            GoalStatus.AUTO_ENGAGED: "[AUTO] ",
            GoalStatus.NEEDS_HUMAN: "[NEEDS HUMAN] ",
        }.get(goal.status, "")

        prefix = "  " * indent + "- "
        lines.append(f"{prefix}{status_icon}**{goal.title}** (`{goal.id}`)")
        lines.append(f"{'  ' * indent}  {goal.description}")
        if goal.tags:
            lines.append(f"{'  ' * indent}  Tags: {', '.join(goal.tags)}")

        # Recurse for children
        child_content = format_goal_tree(goals, goal.id, indent + 1)
        if child_content:
            lines.append(child_content)

    return "\n".join(lines)


INSTRUCTIONS_DIR = REPO_ROOT / "instructions"


def read_instruction_file(name: str, strip_frontmatter: bool = True) -> str:
    """Read a file from instructions/, optionally stripping front matter."""
    path = INSTRUCTIONS_DIR / name
    if not path.exists():
        return ""

    content = path.read_text()

    # Strip YAML front matter
    if strip_frontmatter and content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            content = parts[2].strip()

    return content


def synthesize_claude_md(stage: bool = False) -> str:
    """Generate CLAUDE.md content."""
    # Note: goals loading commented out to reduce CLAUDE.md size
    # goals = load_goals()
    tags = load_tags()
    questions = load_open_questions()

    sections = []

    # System prompt from instructions/prompt.md
    prompt_content = read_instruction_file("prompt.md", strip_frontmatter=True)
    if prompt_content:
        sections.append(prompt_content)
        sections.append("")

    # Header
    sections.append("---")
    sections.append("")
    sections.append(
        "**DO NOT EDIT DIRECTLY** - This file is auto-generated from `instructions/` and `agent-state/`."
    )
    sections.append(
        "The pre-commit hook regenerates it on every commit. Edit the source files instead."
    )
    sections.append("")

    # Auto mode instructions (if enabled)
    if is_auto_mode():
        auto_instructions = get_agent_instructions()
        if auto_instructions:
            sections.append(auto_instructions)
            sections.append("")

    # Tiered, meta-driven inclusion via the shared assembler (each .meta.yaml's claude_md):
    #   full  -> inlined here as the "spine" (IMPORTANT.md, current-protocol.md, profile-digest.md, ...)
    #   long/short -> the Reference Index below   ·   none -> search-only
    docs = collect_docs()

    spine = assemble_full("claude", docs)
    if spine:
        sections.append(spine)
        sections.append("")

    # Tracking system overview from instructions/k_tracking_overview.md
    tracking_overview = read_instruction_file("k_tracking_overview.md", strip_frontmatter=False)
    if tracking_overview:
        sections.append(tracking_overview)
        sections.append("")

    reference_index = render_index("claude", docs)
    if reference_index:
        sections.append(reference_index)
        sections.append("")

    # Current Goals (dynamic from agent-state)
    # NOTE: Commented out to reduce CLAUDE.md size - goals are in agent-state/goals/
    # sections.append("## Current Goals")
    # sections.append("")
    # goal_tree = format_goal_tree(goals)
    # if goal_tree:
    #     sections.append(goal_tree)
    # else:
    #     sections.append("*No goals defined yet.*")
    # sections.append("")

    # Canonical Tags (dynamic from agent-state)
    sections.append("## Canonical Tags")
    sections.append("")
    if tags:
        sections.append("| ID | Name | Description |")
        sections.append("|---|---|---|")
        for tag in sorted(tags, key=lambda t: t.id):
            sections.append(f"| `{tag.id}` | {tag.name} | {tag.description} |")
    else:
        sections.append("*No tags defined yet.*")
    sections.append("")

    # Open Questions (dynamic from agent-state)
    # Compact format - just the questions, no metadata
    if questions:
        sections.append("## Open Questions")
        sections.append("")
        sections.append(
            "Follow up on these with the user. When answered, update `agent-state/questions/open.yaml`."
        )
        for q in questions:
            sections.append(f"- {q.question}")
        sections.append("")

    # Agent Style (from instructions/)
    sections.append("## Agent Behavior")
    sections.append("")
    agent_style = read_instruction_file("agent_style.md")
    if agent_style:
        # Include just the core principles section
        lines = agent_style.split("\n")
        in_core = False
        core_lines = []
        for line in lines:
            if "## Core Principles" in line:
                in_core = True
            elif line.startswith("## ") and in_core:
                break
            elif in_core:
                core_lines.append(line)
        if core_lines:
            sections.append("\n".join(core_lines).strip())
        else:
            sections.append("See `instructions/agent_style.md` for full behavior guide.")
    sections.append("")

    # Code Style (from instructions/)
    sections.append("## Code Style")
    sections.append("")
    sections.append("- Type hints on all functions")
    sections.append("- Pydantic for all data models")
    sections.append("- Use `lib.create` module for entity creation")
    sections.append("- Ruff for formatting (line length 100)")
    sections.append("- See `instructions/code_style.md` for full guide")
    sections.append("")

    # Writing Style (from instructions/)
    sections.append("## Writing Style")
    sections.append("")
    writing_style = read_instruction_file("writing_style.md")
    if writing_style:
        # Extract key sections
        lines = writing_style.split("\n")
        key_sections = []
        for line in lines:
            if line.startswith("## "):
                section_name = line[3:].strip()
                key_sections.append(
                    f"- **{section_name}**: See `instructions/writing_style.md#{section_name.lower().replace(' ', '-')}`"
                )
        if key_sections:
            sections.append("Key guidelines in `instructions/writing_style.md`:")
            sections.extend(key_sections[:6])  # Top 6 sections
        else:
            sections.append("See `instructions/writing_style.md` for documentation guidelines.")
    else:
        sections.append("See `instructions/writing_style.md` for documentation guidelines.")
    sections.append("")
    sections.append("**Critical rules:**")
    sections.append("- All docs need `.meta.yaml` files (see `lib/entities/document_metadata.py`)")
    sections.append("- Use explicit cross-references: `[description](path/to/file.md#section)`")
    sections.append("- Brainstorms/proposals require 3-4 review passes")
    sections.append(
        "- Save external docs with metadata: `lib/external_docs.save_external_document()`"
    )
    sections.append("")

    # Skills & Subagents (from instructions/)
    skills_overview = read_instruction_file("skills_overview.md", strip_frontmatter=False)
    if skills_overview:
        sections.append(skills_overview)
        sections.append("")

    return "\n".join(sections)


def main() -> None:
    """Generate and write CLAUDE.md."""
    import argparse
    import subprocess

    parser = argparse.ArgumentParser(description="Synthesize CLAUDE.md from state files")
    parser.add_argument(
        "--stage",
        action="store_true",
        help="Stage CLAUDE.md for commit after generation (for pre-commit hook)",
    )
    args = parser.parse_args()

    content = synthesize_claude_md(stage=args.stage)
    output_path = REPO_ROOT / "CLAUDE.md"
    output_path.write_text(content)
    print(f"Generated {output_path}")

    if args.stage:
        # Auto-stage CLAUDE.md so it's included in the commit
        subprocess.run(["git", "add", str(output_path)], check=True)
        print(f"Staged {output_path}")


if __name__ == "__main__":
    main()
