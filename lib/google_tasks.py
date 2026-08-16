"""
Google Tasks API integration with OAuth web authentication.

Setup:
1. Go to Google Cloud Console > APIs & Services > Credentials
2. Create OAuth 2.0 Client ID (Desktop app or Web app)
3. Download JSON and save as ~/.config/health-repo/client_secret.json
   OR set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET env vars
4. Run: uv run python scripts/google_tasks.py auth
5. Complete browser auth flow

Usage:
    from lib.google_tasks import GoogleTasks

    tasks = GoogleTasks()
    tasks.list_task_lists()
    tasks.list_tasks("list_id")
    tasks.create_task("list_id", "Task title", notes="Details")
    tasks.update_task("list_id", "task_id", status="completed")
"""

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Load .env from repo root
load_dotenv(Path(__file__).parent.parent / ".env")

# Scopes required for Google Tasks
SCOPES = ["https://www.googleapis.com/auth/tasks"]

# Config paths
CONFIG_DIR = Path.home() / ".config" / "health-repo"
TOKEN_PATH = CONFIG_DIR / "google_tasks_token.json"
CLIENT_SECRET_PATH = CONFIG_DIR / "client_secret.json"


class GoogleTasks:
    """Google Tasks API client with OAuth authentication."""

    def __init__(self):
        self.creds = self._get_credentials()
        self.service = build("tasks", "v1", credentials=self.creds)

    def _get_credentials(self) -> Credentials:
        """Load or refresh credentials."""
        creds = None

        # Load existing token
        if TOKEN_PATH.exists():
            creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

        # Refresh if expired
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self._save_token(creds)
        elif not creds or not creds.valid:
            raise RuntimeError("Not authenticated. Run: uv run python scripts/google_tasks.py auth")

        return creds

    def _save_token(self, creds: Credentials) -> None:
        """Save credentials to token file."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    @classmethod
    def authenticate(cls) -> "GoogleTasks":
        """Run OAuth flow to authenticate. Opens browser."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)

        # Get client config from file or env vars
        client_config = cls._get_client_config()

        flow = InstalledAppFlow.from_client_config(client_config, SCOPES)

        # Run local server for OAuth callback
        creds = flow.run_local_server(port=8080, open_browser=True)

        # Save token
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

        print(f"Authentication successful! Token saved to {TOKEN_PATH}")
        return cls()

    @classmethod
    def _get_client_config(cls) -> dict[str, Any]:
        """Get OAuth client config from file or environment."""
        # Try file first
        if CLIENT_SECRET_PATH.exists():
            with open(CLIENT_SECRET_PATH) as f:
                return json.load(f)

        # Fall back to env vars
        client_id = os.environ.get("GOOGLE_CLIENT_ID")
        client_secret = os.environ.get("GOOGLE_CLIENT_SECRET")

        if client_id and client_secret:
            return {
                "installed": {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": ["http://localhost:8080/"],
                }
            }

        raise RuntimeError(
            f"No OAuth credentials found. Either:\n"
            f"1. Save client_secret.json to {CLIENT_SECRET_PATH}\n"
            f"2. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET env vars"
        )

    # =========================================================================
    # Task Lists
    # =========================================================================

    def list_task_lists(self) -> list[dict[str, Any]]:
        """List all task lists."""
        results = self.service.tasklists().list().execute()
        return results.get("items", [])

    def get_task_list_by_name(self, name: str) -> dict[str, Any] | None:
        """Get a task list by name."""
        lists = self.list_task_lists()
        for lst in lists:
            if lst["title"].lower() == name.lower():
                return lst
        return None

    def create_task_list(self, title: str) -> dict[str, Any]:
        """Create a new task list."""
        return self.service.tasklists().insert(body={"title": title}).execute()

    # =========================================================================
    # Tasks
    # =========================================================================

    def list_tasks(
        self,
        list_id: str = "@default",
        show_completed: bool = False,
        show_hidden: bool = False,
    ) -> list[dict[str, Any]]:
        """
        List tasks in a task list.

        Args:
            list_id: Task list ID or "@default" for primary list
            show_completed: Include completed tasks
            show_hidden: Include hidden tasks
        """
        results = (
            self.service.tasks()
            .list(
                tasklist=list_id,
                showCompleted=show_completed,
                showHidden=show_hidden,
            )
            .execute()
        )
        return results.get("items", [])

    def get_task(self, list_id: str, task_id: str) -> dict[str, Any]:
        """Get a specific task."""
        return self.service.tasks().get(tasklist=list_id, task=task_id).execute()

    def create_task(
        self,
        list_id: str,
        title: str,
        notes: str | None = None,
        due: str | None = None,
        parent: str | None = None,
    ) -> dict[str, Any]:
        """
        Create a new task.

        Args:
            list_id: Task list ID
            title: Task title
            notes: Optional task notes/description
            due: Optional due date (RFC 3339, e.g., "2025-12-25T00:00:00.000Z")
            parent: Optional parent task ID for subtasks
        """
        body: dict[str, Any] = {"title": title}
        if notes:
            body["notes"] = notes
        if due:
            body["due"] = due

        return self.service.tasks().insert(tasklist=list_id, body=body, parent=parent).execute()

    def update_task(
        self,
        list_id: str,
        task_id: str,
        title: str | None = None,
        notes: str | None = None,
        status: str | None = None,
        due: str | None = None,
    ) -> dict[str, Any]:
        """
        Update an existing task.

        Args:
            list_id: Task list ID
            task_id: Task ID
            title: New title (optional)
            notes: New notes (optional)
            status: "needsAction" or "completed" (optional)
            due: New due date (optional)
        """
        # Get current task
        task = self.get_task(list_id, task_id)

        # Update fields
        if title is not None:
            task["title"] = title
        if notes is not None:
            task["notes"] = notes
        if status is not None:
            task["status"] = status
        if due is not None:
            task["due"] = due

        return self.service.tasks().update(tasklist=list_id, task=task_id, body=task).execute()

    def complete_task(self, list_id: str, task_id: str) -> dict[str, Any]:
        """Mark a task as completed."""
        return self.update_task(list_id, task_id, status="completed")

    def delete_task(self, list_id: str, task_id: str) -> None:
        """Delete a task."""
        self.service.tasks().delete(tasklist=list_id, task=task_id).execute()

    def move_task(
        self,
        list_id: str,
        task_id: str,
        previous: str | None = None,
        parent: str | None = None,
    ) -> dict[str, Any]:
        """
        Move a task to a different position.

        Args:
            list_id: Task list ID
            task_id: Task ID to move
            previous: Task ID to insert after (None = move to top)
            parent: Parent task ID (for making subtasks)
        """
        return (
            self.service.tasks()
            .move(tasklist=list_id, task=task_id, previous=previous, parent=parent)
            .execute()
        )


# =========================================================================
# Convenience functions
# =========================================================================


def get_or_create_list(tasks: GoogleTasks, name: str) -> dict[str, Any]:
    """Get a task list by name, creating it if it doesn't exist."""
    lst = tasks.get_task_list_by_name(name)
    if lst:
        return lst
    return tasks.create_task_list(name)


def add_health_task(
    title: str,
    notes: str | None = None,
    list_name: str = "Health",
    due: str | None = None,
) -> dict[str, Any]:
    """
    Convenience function to add a task to the Health list.

    Args:
        title: Task title
        notes: Optional notes
        list_name: Task list name (default: "Health")
        due: Optional due date
    """
    tasks = GoogleTasks()
    lst = get_or_create_list(tasks, list_name)
    return tasks.create_task(lst["id"], title, notes=notes, due=due)
