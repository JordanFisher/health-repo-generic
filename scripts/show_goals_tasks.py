#!/usr/bin/env python3
"""Display goals and tasks in a hierarchical tree view.

Usage:
    uv run python scripts/show_goals_tasks.py              # Show all goals with tasks
    uv run python scripts/show_goals_tasks.py --active     # Only active/in-progress items
    uv run python scripts/show_goals_tasks.py --goal 2511-7HS8z  # Show specific goal tree
    uv run python scripts/show_goals_tasks.py --tasks-only # Only show tasks
    uv run python scripts/show_goals_tasks.py --json       # Output as JSON
"""

import argparse
import json
import sys
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.entities.goal import Goal, GoalStatus
from lib.entities.task import Task, TaskPriority, TaskStatus
from lib.storage.yaml_store import load_entities

REPO_ROOT = Path(__file__).parent.parent
GOALS_PATH = REPO_ROOT / "agent-state" / "goals" / "top-level.yaml"
TASKS_PATH = REPO_ROOT / "agent-state" / "tasks" / "active.yaml"

# ANSI colors
COLORS = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "white": "\033[37m",
}


def color(text: str, *styles: str) -> str:
    """Apply ANSI color codes to text."""
    codes = "".join(COLORS.get(s, "") for s in styles)
    return f"{codes}{text}{COLORS['reset']}"


def status_color(status: str) -> str:
    """Get color for a status."""
    status_colors = {
        "active": "green",
        "in_progress": "cyan",
        "pending": "yellow",
        "blocked": "red",
        "paused": "dim",
        "completed": "dim",
        "cancelled": "dim",
    }
    return status_colors.get(status.lower(), "white")


def priority_symbol(priority: TaskPriority) -> str:
    """Get symbol for task priority."""
    symbols = {
        TaskPriority.P0: color("!!!", "red", "bold"),
        TaskPriority.P1: color("!!", "yellow", "bold"),
        TaskPriority.P2: color("!", "blue"),
        TaskPriority.P3: color("·", "dim"),
    }
    return symbols.get(priority, "")


def status_icon(status: str) -> str:
    """Get icon for a status."""
    icons = {
        "active": "●",
        "in_progress": "▶",
        "pending": "○",
        "blocked": "✗",
        "paused": "⏸",
        "completed": "✓",
        "cancelled": "—",
    }
    return icons.get(status.lower(), "?")


def load_goals() -> list[Goal]:
    """Load all goals."""
    if not GOALS_PATH.exists():
        return []
    return load_entities(GOALS_PATH, Goal)


def load_tasks() -> list[Task]:
    """Load all tasks."""
    if not TASKS_PATH.exists():
        return []
    return load_entities(TASKS_PATH, Task)


def build_goal_tree(goals: list[Goal]) -> dict:
    """Build a tree structure of goals."""
    # Index goals by ID
    goal_map = {g.id: g for g in goals}

    # Find root goals (no parent)
    roots = [g for g in goals if g.parent_id is None]

    # Build children map
    children_map: dict[str, list[Goal]] = {}
    for g in goals:
        if g.parent_id:
            if g.parent_id not in children_map:
                children_map[g.parent_id] = []
            children_map[g.parent_id].append(g)

    return {
        "roots": roots,
        "children_map": children_map,
        "goal_map": goal_map,
    }


def print_goal(
    goal: Goal,
    tasks: list[Task],
    children_map: dict[str, list[Goal]],
    indent: int = 0,
    active_only: bool = False,
    show_tasks: bool = True,
) -> None:
    """Print a goal and its children/tasks recursively."""
    prefix = "  " * indent

    # Skip if active_only and goal is not active
    if active_only and goal.status != GoalStatus.ACTIVE:
        return

    # Goal line
    icon = status_icon(goal.status.value)
    status_str = color(f"[{goal.status.value}]", status_color(goal.status.value))
    title = color(goal.title, "bold") if goal.status == GoalStatus.ACTIVE else goal.title
    print(f"{prefix}{icon} {status_str} {title}")
    print(f"{prefix}  {color(goal.id, 'dim')} | P{goal.priority}")

    # Show tasks for this goal
    if show_tasks:
        goal_tasks = [t for t in tasks if t.goal_id == goal.id]
        if active_only:
            goal_tasks = [
                t
                for t in goal_tasks
                if t.status not in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)
            ]

        for task in sorted(goal_tasks, key=lambda t: (t.priority.value, t.created_at)):
            print_task(task, indent + 1)

    # Recurse to children
    children = children_map.get(goal.id, [])
    for child in sorted(children, key=lambda g: (g.priority, g.title)):
        print_goal(child, tasks, children_map, indent + 1, active_only, show_tasks)


def print_task(task: Task, indent: int = 0) -> None:
    """Print a single task."""
    prefix = "  " * indent

    icon = status_icon(task.status.value)
    status_str = color(f"[{task.status.value}]", status_color(task.status.value))
    priority = priority_symbol(task.priority)

    # Format title based on status
    if task.status == TaskStatus.IN_PROGRESS:
        title = color(task.title, "cyan", "bold")
    elif task.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED):
        title = color(task.title, "dim")
    else:
        title = task.title

    print(f"{prefix}├─ {icon} {priority} {status_str} {title}")
    print(
        f"{prefix}│  {color(task.id, 'dim')} | {color(task.deliverable[:60] + '...' if len(task.deliverable) > 60 else task.deliverable, 'dim')}"
    )

    if task.status == TaskStatus.BLOCKED and task.blocking_reason:
        print(f"{prefix}│  {color('BLOCKED:', 'red')} {task.blocking_reason}")


def show_tasks_only(tasks: list[Task], active_only: bool = False) -> None:
    """Show only tasks, grouped by status."""
    if active_only:
        tasks = [t for t in tasks if t.status not in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)]

    # Group by status
    by_status: dict[TaskStatus, list[Task]] = {}
    for task in tasks:
        if task.status not in by_status:
            by_status[task.status] = []
        by_status[task.status].append(task)

    # Order for display
    status_order = [
        TaskStatus.IN_PROGRESS,
        TaskStatus.BLOCKED,
        TaskStatus.PENDING,
        TaskStatus.COMPLETED,
        TaskStatus.CANCELLED,
    ]

    for status in status_order:
        if status not in by_status:
            continue
        status_tasks = by_status[status]

        print(f"\n{color(f'=== {status.value.upper()} ({len(status_tasks)}) ===', 'bold')}")
        for task in sorted(status_tasks, key=lambda t: (t.priority.value, t.created_at)):
            print_task(task, 0)


def export_json(goals: list[Goal], tasks: list[Task]) -> str:
    """Export goals and tasks as JSON."""
    goal_tree = build_goal_tree(goals)

    def goal_to_dict(goal: Goal) -> dict:
        children = goal_tree["children_map"].get(goal.id, [])
        goal_tasks = [t for t in tasks if t.goal_id == goal.id]

        return {
            "id": goal.id,
            "title": goal.title,
            "description": goal.description,
            "status": goal.status.value,
            "priority": goal.priority,
            "tasks": [
                {
                    "id": t.id,
                    "title": t.title,
                    "status": t.status.value,
                    "priority": t.priority.value,
                    "deliverable": t.deliverable,
                }
                for t in goal_tasks
            ],
            "children": [goal_to_dict(c) for c in children],
        }

    root_dicts = [goal_to_dict(g) for g in goal_tree["roots"]]
    return json.dumps(root_dicts, indent=2)


def main():
    parser = argparse.ArgumentParser(description="Display goals and tasks hierarchy")
    parser.add_argument("--active", action="store_true", help="Only show active/in-progress items")
    parser.add_argument("--goal", type=str, help="Show specific goal tree by ID")
    parser.add_argument("--tasks-only", action="store_true", help="Only show tasks")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    goals = load_goals()
    tasks = load_tasks()

    if args.json:
        print(export_json(goals, tasks))
        return

    if args.tasks_only:
        show_tasks_only(tasks, args.active)
        return

    goal_tree = build_goal_tree(goals)

    # Filter to specific goal if requested
    if args.goal:
        roots = [g for g in goals if g.id == args.goal]
        if not roots:
            print(f"Goal not found: {args.goal}")
            sys.exit(1)
    else:
        roots = goal_tree["roots"]

    print(color("\n📊 Goals & Tasks Hierarchy\n", "bold"))
    print(f"Goals: {len(goals)} | Tasks: {len(tasks)}")
    print(
        f"Active tasks: {len([t for t in tasks if t.status not in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)])}"
    )
    print("-" * 60)

    for root in sorted(roots, key=lambda g: (g.priority, g.title)):
        print()
        print_goal(root, tasks, goal_tree["children_map"], 0, args.active)

    print()


if __name__ == "__main__":
    main()
