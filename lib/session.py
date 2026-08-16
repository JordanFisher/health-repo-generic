"""Session and provenance management for Health-Repo.

This module provides utilities for tracking the current conversation context
and generating provenance information for entities.

Usage:
    from lib.session import get_provenance

    # Sessions auto-initialize on first use - no explicit init needed!
    # Just call get_provenance() when creating entities
    provenance = get_provenance("Extracted from user's brainstorming notes")

    # Optional: explicit init with custom conversation ID
    from lib.session import init_session
    init_session(conversation_id="custom-id")
"""

import os
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from lib.entities.base import Provenance
from lib.id import generate_id

# Repository root
REPO_ROOT = Path(__file__).parent.parent


@dataclass
class SessionContext:
    """Current session context."""

    conversation_id: str
    log_path: Path
    started_at: datetime
    username: str
    git_sha: str
    entries: list[str] = field(default_factory=list)


# Global session state
_current_session: SessionContext | None = None


def _get_username() -> str:
    """Get the current username."""
    # Try various methods
    username = os.environ.get("USER") or os.environ.get("USERNAME")
    if username:
        return username

    try:
        import pwd

        return pwd.getpwuid(os.getuid()).pw_name
    except Exception:
        pass

    try:
        result = subprocess.run(["whoami"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass

    return "unknown"


def _get_git_sha() -> str:
    """Get the current git SHA."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            cwd=REPO_ROOT,
        )
        if result.returncode == 0:
            return result.stdout.strip()[:12]  # Short SHA
    except Exception:
        pass
    return "unknown"


def generate_conversation_id() -> str:
    """Generate a unique conversation ID."""
    return f"conv-{generate_id()}"


def init_session(
    conversation_id: str | None = None,
) -> SessionContext:
    """
    Initialize a new session context.

    Note: Sessions auto-initialize on first use (when get_provenance() is called).
    Explicit init is only needed if you want to set a custom conversation_id.

    Args:
        conversation_id: Unique ID for this conversation. Auto-generated if not provided.

    Returns:
        The initialized SessionContext
    """
    global _current_session

    conv_id = conversation_id or generate_conversation_id()
    log_path = REPO_ROOT / "logs" / "conversations" / f"{conv_id}.md"

    username = _get_username()
    git_sha = _get_git_sha()
    started_at = datetime.now(UTC)

    _current_session = SessionContext(
        conversation_id=conv_id,
        log_path=log_path,
        started_at=started_at,
        username=username,
        git_sha=git_sha,
        entries=[],
    )

    # Create log file with header
    log_path.parent.mkdir(parents=True, exist_ok=True)
    header = f"""# Session Log: {conv_id}

- **User:** {username}
- **Started:** {started_at.isoformat()}
- **Git SHA:** {git_sha}

---

## Entity Log

"""
    log_path.write_text(header)

    return _current_session


def get_session() -> SessionContext | None:
    """Get the current session context, or None if not initialized."""
    return _current_session


def require_session() -> SessionContext:
    """
    Get the current session context, auto-initializing if needed.

    This enables transparent session management - no explicit init_session() call required.
    Sessions are automatically created on first use.
    """
    global _current_session
    if _current_session is None:
        # Auto-initialize with a generated conversation ID
        _current_session = init_session()
    return _current_session


def get_provenance(context_summary: str) -> Provenance:
    """
    Create a Provenance object for the current session.

    Args:
        context_summary: 1-2 sentence summary of why/how this entity was created

    Returns:
        Provenance object linked to current session

    Raises:
        RuntimeError: If no session initialized
    """
    session = require_session()

    return Provenance(
        conversation_id=session.conversation_id,
        context_summary=context_summary,
        full_log_path=str(session.log_path.relative_to(REPO_ROOT)),
    )


def log_entity_creation(entity_type: str, entity_id: str, title_or_summary: str) -> None:
    """
    Log an entity creation to the session log.

    Args:
        entity_type: Type of entity (Goal, Insight, Question, etc.)
        entity_id: The entity's ID
        title_or_summary: Brief description (title for goals, truncated content for insights)
    """
    session = require_session()

    timestamp = datetime.now(UTC).strftime("%H:%M:%S")
    entry = f"- `{timestamp}` **{entity_type}** `{entity_id}`: {title_or_summary}\n"

    session.entries.append(entry)

    # Append to log file
    with open(session.log_path, "a") as f:
        f.write(entry)


def clear_session() -> None:
    """Clear the current session context."""
    global _current_session
    _current_session = None


def end_session(summary: str | None = None) -> Path:
    """
    End the session and finalize the log.

    Args:
        summary: Optional summary to append at end of log

    Returns:
        Path to the session log file
    """
    session = require_session()

    # Append footer
    ended_at = datetime.now(UTC)
    footer = f"""
---

## Session End

- **Ended:** {ended_at.isoformat()}
- **Duration:** {ended_at - session.started_at}
- **Entities created:** {len(session.entries)}
"""
    if summary:
        footer += f"\n### Summary\n{summary}\n"

    with open(session.log_path, "a") as f:
        f.write(footer)

    log_path = session.log_path
    clear_session()
    return log_path
