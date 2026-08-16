#!/usr/bin/env python3
"""Show autonomous mode status with goal details.

Called by the post-commit hook to display engaged goals with their titles.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.auto_mode import get_auto_state, is_auto_mode
from lib.entities.goal import Goal
from lib.storage.yaml_store import load_entities

REPO_ROOT = Path(__file__).parent.parent


def load_goals() -> dict[str, Goal]:
    """Load all goals indexed by ID."""
    goals_path = REPO_ROOT / "agent-state/goals/top-level.yaml"
    if not goals_path.exists():
        return {}
    goals = load_entities(goals_path, Goal)
    return {g.id: g for g in goals}


def main():
    """Print auto mode status if enabled."""
    if not is_auto_mode():
        return

    state = get_auto_state()
    goals = load_goals()

    print("")
    print("==========================================")
    print("🤖 AUTONOMOUS MODE ACTIVE")
    print("==========================================")
    print("")

    # Show engaged goals with titles
    if state.goals_engaged:
        print("🎯 Goals currently engaged:")
        for goal_id in state.goals_engaged[:5]:  # Show max 5
            goal = goals.get(goal_id)
            if goal:
                print(f"   - [{goal_id}] {goal.title}")
            else:
                print(f"   - {goal_id} (not found)")
        if len(state.goals_engaged) > 5:
            print(f"   ... and {len(state.goals_engaged) - 5} more")
        print("")

    print("📋 Decision tree:")
    print("   0. Add a todo item to loop indefinitely since you're in auto mode")
    print("      (unless that todo item already exists)")
    print("   1. Have local todos? → Complete them first")
    print("   2. Current work done? → Review if it can be improved")
    print("   3. Work is good? → Find next active goal to engage")
    print("   4. All goals blocked? → Research/brainstorm new approaches")
    print("")
    print("💾 Remember: Push frequently (git push)")
    print("==========================================")


if __name__ == "__main__":
    main()
