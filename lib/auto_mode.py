"""Autonomous mode management for Health-Repo.

Manages the global autonomous mode state that controls agent behavior
when the user is not actively supervising.

Usage:
    from lib.auto_mode import enable_auto_mode, is_auto_mode, get_auto_state

    # Enable autonomous mode
    enable_auto_mode()

    # Check if in auto mode
    if is_auto_mode():
        # Work autonomously on goals
        ...

    # Disable when human returns
    disable_auto_mode()
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).parent.parent
AUTO_MODE_PATH = REPO_ROOT / "auto_mode.yaml"


@dataclass
class AutoModeState:
    """Current autonomous mode state."""

    enabled: bool = False
    enabled_at: datetime | None = None
    enabled_by: str | None = None  # Username who enabled it
    session_id: str | None = None  # Conversation that enabled it
    work_log: list[str] = field(default_factory=list)  # Brief log of autonomous actions
    goals_engaged: list[str] = field(default_factory=list)  # Goal IDs being worked on


def _load_state() -> AutoModeState:
    """Load auto mode state from file."""
    if not AUTO_MODE_PATH.exists():
        return AutoModeState()

    try:
        with open(AUTO_MODE_PATH) as f:
            data = yaml.safe_load(f) or {}
        return AutoModeState(
            enabled=data.get("enabled", False),
            enabled_at=datetime.fromisoformat(data["enabled_at"])
            if data.get("enabled_at")
            else None,
            enabled_by=data.get("enabled_by"),
            session_id=data.get("session_id"),
            work_log=data.get("work_log", []),
            goals_engaged=data.get("goals_engaged", []),
        )
    except Exception:
        return AutoModeState()


def _save_state(state: AutoModeState) -> None:
    """Save auto mode state to file."""
    data: dict[str, Any] = {
        "enabled": state.enabled,
        "enabled_at": state.enabled_at.isoformat() if state.enabled_at else None,
        "enabled_by": state.enabled_by,
        "session_id": state.session_id,
        "work_log": state.work_log[-50:],  # Keep last 50 entries
        "goals_engaged": state.goals_engaged,
    }
    with open(AUTO_MODE_PATH, "w") as f:
        yaml.safe_dump(data, f, default_flow_style=False)


def is_auto_mode() -> bool:
    """Check if autonomous mode is currently enabled."""
    return _load_state().enabled


def get_auto_state() -> AutoModeState:
    """Get the full auto mode state."""
    return _load_state()


def enable_auto_mode(username: str | None = None, session_id: str | None = None) -> AutoModeState:
    """
    Enable autonomous mode.

    Args:
        username: User who enabled it (for audit trail)
        session_id: Conversation ID that enabled it

    Returns:
        The updated state
    """
    state = _load_state()
    state.enabled = True
    state.enabled_at = datetime.now(UTC)
    state.enabled_by = username
    state.session_id = session_id
    state.work_log.append(f"{datetime.now(UTC).isoformat()}: Auto mode enabled")
    _save_state(state)
    _regenerate_claude_md()
    return state


def _regenerate_claude_md() -> None:
    """Regenerate CLAUDE.md after auto mode state changes."""
    import subprocess

    script_path = REPO_ROOT / "scripts" / "synthesize_agent.py"
    if script_path.exists():
        subprocess.run(["uv", "run", "python", str(script_path)], cwd=REPO_ROOT, check=False)


def disable_auto_mode(reason: str | None = None) -> AutoModeState:
    """
    Disable autonomous mode.

    Args:
        reason: Optional reason for disabling

    Returns:
        The updated state
    """
    state = _load_state()
    state.enabled = False
    log_msg = f"{datetime.now(UTC).isoformat()}: Auto mode disabled"
    if reason:
        log_msg += f" - {reason}"
    state.work_log.append(log_msg)
    _save_state(state)
    _regenerate_claude_md()
    return state


def log_auto_action(action: str) -> None:
    """
    Log an action taken during autonomous mode.

    Args:
        action: Brief description of the action
    """
    state = _load_state()
    state.work_log.append(f"{datetime.now(UTC).isoformat()}: {action}")
    _save_state(state)


def engage_goal(goal_id: str) -> None:
    """Mark a goal as being auto-engaged."""
    state = _load_state()
    if goal_id not in state.goals_engaged:
        state.goals_engaged.append(goal_id)
        state.work_log.append(f"{datetime.now(UTC).isoformat()}: Engaged goal {goal_id}")
    _save_state(state)


def disengage_goal(goal_id: str) -> None:
    """Remove a goal from auto-engaged list."""
    state = _load_state()
    if goal_id in state.goals_engaged:
        state.goals_engaged.remove(goal_id)
        state.work_log.append(f"{datetime.now(UTC).isoformat()}: Disengaged goal {goal_id}")
    _save_state(state)


def _load_goals() -> dict[str, str]:
    """Load goal titles indexed by ID."""
    from lib.entities.goal import Goal
    from lib.storage.yaml_store import load_entities

    goals_path = REPO_ROOT / "agent-state/goals/top-level.yaml"
    if not goals_path.exists():
        return {}
    goals = load_entities(goals_path, Goal)
    return {g.id: g.title for g in goals}


def get_agent_instructions() -> str:
    """
    Generate the agent instructions for autonomous mode.

    Returns:
        Markdown-formatted instructions to inject into CLAUDE.md
    """
    state = _load_state()

    if not state.enabled:
        return ""

    # Build engaged goals string with titles
    goals_dict = _load_goals()
    if state.goals_engaged:
        goals_lines = []
        for gid in state.goals_engaged[:5]:
            title = goals_dict.get(gid, "Unknown")
            goals_lines.append(f"  - `{gid}`: {title}")
        if len(state.goals_engaged) > 5:
            goals_lines.append(f"  - ... and {len(state.goals_engaged) - 5} more")
        goals_str = "\n".join(goals_lines)
    else:
        goals_str = "  none"

    return """
## AUTONOMOUS MODE ACTIVE

You are operating in **fully autonomous mode**. The user has stepped away and trusts you
to make progress on active goals.

### Autonomous Behavior Guidelines

1. **Work through active goals by priority** (P1 first, then P2, etc.)
   - Focus on goals with status `active` or `auto_engaged`
   - If a goal requires human decision/review, mark it `needs_human` and move on

2. **When all goals are blocked or need human input:**
   - Brainstorm new approaches to existing problems
   - Analyze external documents for insights
   - Research and propose new goals
   - Clean up and organize existing entities

3. **Two-way door decisions (reversible, non-destructive):**
   - You MAY execute these autonomously
   - Mark goals as `auto_engaged` when you start
   - Examples: research, analysis, writing proposals, creating insights/questions

4. **One-way door decisions (irreversible or destructive):**
   - Do NOT execute these autonomously
   - Mark goals as `needs_human` with clear explanation
   - Examples: deleting data, external communications, major architecture commits

5. **Logging:**
   - Use `log_auto_action()` to record significant actions
   - Commit changes regularly with clear messages
   - Create insights for discoveries

6. **Session continuity:**
   - If you're starting a new session, check the work_log for context
   - Continue where the previous session left off

7. **Keep track of questions and insights:**
    - Create questions for any uncertainties encountered (use the relevant Skills)
    - Document insights gained during autonomous work
    - Update these as you go. You'll use them once you leave auto mode to have interesting conversations with the user

MOST IMPORTANT: your todo list should ALWAYS have an incomplete item at the end to remind you to add more things to your todo list. If your todo list does NOT have this meta item on it, stop everything and do this first!

### Current Auto Mode Status
- Enabled: {enabled_at}
- By: {enabled_by}
- Goals engaged:
{goals_engaged}
""".format(
        enabled_at=state.enabled_at.isoformat() if state.enabled_at else "unknown",
        enabled_by=state.enabled_by or "unknown",
        goals_engaged=goals_str,
    )
