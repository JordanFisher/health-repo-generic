#!/usr/bin/env python3
"""
CLI for Google Tasks integration.

Usage:
    # Authenticate (first time)
    uv run python scripts/google_tasks.py auth

    # List all task lists
    uv run python scripts/google_tasks.py lists

    # List tasks in a list
    uv run python scripts/google_tasks.py list Health
    uv run python scripts/google_tasks.py list Health --show-completed

    # Create a task
    uv run python scripts/google_tasks.py create Health "Schedule carotid ultrasound"
    uv run python scripts/google_tasks.py create Health "Get <drug> prescription" --notes "Ask GP"

    # Update a task
    uv run python scripts/google_tasks.py update Health <task_id> --status completed
    uv run python scripts/google_tasks.py complete Health <task_id>

    # Delete a task
    uv run python scripts/google_tasks.py delete Health <task_id>
"""

import argparse
import sys
from datetime import datetime

from lib.google_tasks import GoogleTasks, get_or_create_list


def cmd_auth(args: argparse.Namespace) -> None:
    """Authenticate with Google."""
    GoogleTasks.authenticate()


def cmd_lists(args: argparse.Namespace) -> None:
    """List all task lists."""
    tasks = GoogleTasks()
    lists = tasks.list_task_lists()

    if not lists:
        print("No task lists found.")
        return

    print(f"{'Title':<30} {'ID'}")
    print("-" * 60)
    for lst in lists:
        print(f"{lst['title']:<30} {lst['id']}")


def cmd_list_tasks(args: argparse.Namespace) -> None:
    """List tasks in a task list."""
    tasks = GoogleTasks()

    # Get list by name
    lst = tasks.get_task_list_by_name(args.list_name)
    if not lst:
        print(f"Task list '{args.list_name}' not found.")
        sys.exit(1)

    task_items = tasks.list_tasks(
        lst["id"],
        show_completed=args.show_completed,
        show_hidden=args.show_hidden,
    )

    if not task_items:
        print(f"No tasks in '{args.list_name}'.")
        return

    print(f"\nTasks in '{args.list_name}':\n")
    for task in task_items:
        status = "[x]" if task.get("status") == "completed" else "[ ]"
        title = task["title"]
        task_id = task["id"]
        notes = task.get("notes", "")
        due = task.get("due", "")

        print(f"{status} {title}")
        if notes:
            # Truncate notes for display
            notes_preview = notes[:60] + "..." if len(notes) > 60 else notes
            print(f"    Notes: {notes_preview}")
        if due:
            print(f"    Due: {due[:10]}")
        print(f"    ID: {task_id}")
        print()


def cmd_create(args: argparse.Namespace) -> None:
    """Create a new task."""
    tasks = GoogleTasks()

    # Get or create list
    lst = get_or_create_list(tasks, args.list_name)

    # Parse due date if provided
    due = None
    if args.due:
        try:
            # Accept YYYY-MM-DD format
            dt = datetime.strptime(args.due, "%Y-%m-%d")
            due = dt.strftime("%Y-%m-%dT00:00:00.000Z")
        except ValueError:
            print(f"Invalid date format: {args.due}. Use YYYY-MM-DD.")
            sys.exit(1)

    task = tasks.create_task(
        lst["id"],
        args.title,
        notes=args.notes,
        due=due,
    )

    print(f"Created task: {task['title']}")
    print(f"ID: {task['id']}")
    if args.notes:
        print(f"Notes: {args.notes}")


def cmd_update(args: argparse.Namespace) -> None:
    """Update a task."""
    tasks = GoogleTasks()

    lst = tasks.get_task_list_by_name(args.list_name)
    if not lst:
        print(f"Task list '{args.list_name}' not found.")
        sys.exit(1)

    # Parse due date if provided
    due = None
    if args.due:
        try:
            dt = datetime.strptime(args.due, "%Y-%m-%d")
            due = dt.strftime("%Y-%m-%dT00:00:00.000Z")
        except ValueError:
            print(f"Invalid date format: {args.due}. Use YYYY-MM-DD.")
            sys.exit(1)

    task = tasks.update_task(
        lst["id"],
        args.task_id,
        title=args.title,
        notes=args.notes,
        status=args.status,
        due=due,
    )

    print(f"Updated task: {task['title']}")


def cmd_complete(args: argparse.Namespace) -> None:
    """Mark a task as completed."""
    tasks = GoogleTasks()

    lst = tasks.get_task_list_by_name(args.list_name)
    if not lst:
        print(f"Task list '{args.list_name}' not found.")
        sys.exit(1)

    task = tasks.complete_task(lst["id"], args.task_id)
    print(f"Completed: {task['title']}")


def cmd_delete(args: argparse.Namespace) -> None:
    """Delete a task."""
    tasks = GoogleTasks()

    lst = tasks.get_task_list_by_name(args.list_name)
    if not lst:
        print(f"Task list '{args.list_name}' not found.")
        sys.exit(1)

    tasks.delete_task(lst["id"], args.task_id)
    print(f"Deleted task {args.task_id}")


def cmd_move(args: argparse.Namespace) -> None:
    """Move a task to a different position."""
    tasks = GoogleTasks()

    lst = tasks.get_task_list_by_name(args.list_name)
    if not lst:
        print(f"Task list '{args.list_name}' not found.")
        sys.exit(1)

    task = tasks.move_task(
        lst["id"],
        args.task_id,
        previous=args.after,
    )

    if args.after:
        print(f"Moved '{task['title']}' after specified task")
    else:
        print(f"Moved '{task['title']}' to top")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Google Tasks CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # auth
    subparsers.add_parser("auth", help="Authenticate with Google")

    # lists
    subparsers.add_parser("lists", help="List all task lists")

    # list (tasks in a list)
    p_list = subparsers.add_parser("list", help="List tasks in a task list")
    p_list.add_argument("list_name", help="Name of the task list")
    p_list.add_argument("--show-completed", action="store_true", help="Include completed tasks")
    p_list.add_argument("--show-hidden", action="store_true", help="Include hidden tasks")

    # create
    p_create = subparsers.add_parser("create", help="Create a new task")
    p_create.add_argument("list_name", help="Name of the task list")
    p_create.add_argument("title", help="Task title")
    p_create.add_argument("--notes", "-n", help="Task notes/description")
    p_create.add_argument("--due", "-d", help="Due date (YYYY-MM-DD)")

    # update
    p_update = subparsers.add_parser("update", help="Update a task")
    p_update.add_argument("list_name", help="Name of the task list")
    p_update.add_argument("task_id", help="Task ID")
    p_update.add_argument("--title", "-t", help="New title")
    p_update.add_argument("--notes", "-n", help="New notes")
    p_update.add_argument("--status", "-s", choices=["needsAction", "completed"], help="New status")
    p_update.add_argument("--due", "-d", help="New due date (YYYY-MM-DD)")

    # complete
    p_complete = subparsers.add_parser("complete", help="Mark a task as completed")
    p_complete.add_argument("list_name", help="Name of the task list")
    p_complete.add_argument("task_id", help="Task ID")

    # delete
    p_delete = subparsers.add_parser("delete", help="Delete a task")
    p_delete.add_argument("list_name", help="Name of the task list")
    p_delete.add_argument("task_id", help="Task ID")

    # move
    p_move = subparsers.add_parser("move", help="Move a task (default: to top)")
    p_move.add_argument("list_name", help="Name of the task list")
    p_move.add_argument("task_id", help="Task ID to move")
    p_move.add_argument("--after", "-a", help="Task ID to insert after (omit for top)")

    args = parser.parse_args()

    commands = {
        "auth": cmd_auth,
        "lists": cmd_lists,
        "list": cmd_list_tasks,
        "create": cmd_create,
        "update": cmd_update,
        "complete": cmd_complete,
        "delete": cmd_delete,
        "move": cmd_move,
    }

    commands[args.command](args)


if __name__ == "__main__":
    main()
