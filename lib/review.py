"""Human review management for Health-Repo.

Provides utilities for tracking and surfacing items that need human review.

Usage:
    from lib.review import get_items_needing_review, print_review_summary

    # Get all items needing review
    items = get_items_needing_review()

    # Print summary for session start
    print_review_summary()

    # Mark items as viewed when showing to human
    mark_items_viewed(items)
"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from lib.entities.goal import Goal, GoalStatus
from lib.entities.goal_proposal import GoalProposal
from lib.entities.insight import Insight
from lib.entities.question import Question
from lib.storage.yaml_store import load_entities, load_jsonl, save_entities

REPO_ROOT = Path(__file__).parent.parent


@dataclass
class ReviewItem:
    """An item needing human review."""

    entity_type: str
    entity_id: str
    title_or_summary: str
    overview: str  # What the agent needs from the human
    priority: int = 3  # 1 = highest
    source_file: str = ""
    previously_viewed: bool = False
    last_viewed_at: datetime | None = None


def get_items_needing_review() -> list[ReviewItem]:
    """
    Get all entities across the system that need human review.

    Returns:
        List of ReviewItem objects sorted by priority
    """
    items: list[ReviewItem] = []

    # Check goals
    goals_path = REPO_ROOT / "agent-state/goals/top-level.yaml"
    if goals_path.exists():
        goals = load_entities(goals_path, Goal)
        for goal in goals:
            # Goals with needs_human status
            if goal.status == GoalStatus.NEEDS_HUMAN:
                items.append(
                    ReviewItem(
                        entity_type="Goal",
                        entity_id=goal.id,
                        title_or_summary=goal.title,
                        overview=goal.blocking_reason or "Goal requires human decision",
                        priority=goal.priority,
                        source_file=str(goals_path),
                    )
                )
            # Goals with needs_human_review flag
            if goal.needs_human_review:
                items.append(
                    ReviewItem(
                        entity_type="Goal",
                        entity_id=goal.id,
                        title_or_summary=goal.title,
                        overview=goal.needs_human_review_overview or "Review requested",
                        priority=goal.priority,
                        source_file=str(goals_path),
                    )
                )

    # Check goal proposals (all pending proposals implicitly need review)
    proposals_path = REPO_ROOT / "agent-state/goal-proposals/pending.yaml"
    if proposals_path.exists():
        proposals = load_entities(proposals_path, GoalProposal)
        for prop in proposals:
            if prop.status == "proposed":
                items.append(
                    ReviewItem(
                        entity_type="GoalProposal",
                        entity_id=prop.id,
                        title_or_summary=prop.title,
                        overview=f"Proposed goal: {prop.rationale[:100]}...",
                        priority=prop.proposed_priority,
                        source_file=str(proposals_path),
                        previously_viewed=prop.was_previously_viewed(),
                        last_viewed_at=prop.last_human_viewed_at,
                    )
                )

    # Check insights with review flag
    insights_path = REPO_ROOT / "agent-state/insights/log.jsonl"
    if insights_path.exists():
        insights = load_jsonl(insights_path, Insight)
        for insight in insights:
            if insight.needs_human_review:
                items.append(
                    ReviewItem(
                        entity_type="Insight",
                        entity_id=insight.id,
                        title_or_summary=insight.content[:80] + "...",
                        overview=insight.needs_human_review_overview or "Review requested",
                        priority=3,
                        source_file=str(insights_path),
                    )
                )

    # Check questions with review flag
    questions_path = REPO_ROOT / "agent-state/questions/open.yaml"
    if questions_path.exists():
        questions = load_entities(questions_path, Question)
        for q in questions:
            if q.needs_human_review:
                items.append(
                    ReviewItem(
                        entity_type="Question",
                        entity_id=q.id,
                        title_or_summary=q.question[:80] + "...",
                        overview=q.needs_human_review_overview or "Review requested",
                        priority=q.priority,
                        source_file=str(questions_path),
                    )
                )

    # Sort by priority (lowest number = highest priority)
    return sorted(items, key=lambda x: x.priority)


def get_pending_goal_proposals() -> list[GoalProposal]:
    """Get all pending goal proposals."""
    proposals_path = REPO_ROOT / "agent-state/goal-proposals/pending.yaml"
    if not proposals_path.exists():
        return []
    proposals = load_entities(proposals_path, GoalProposal)
    return [p for p in proposals if p.status == "proposed"]


def print_review_summary() -> str:
    """
    Generate a summary of items needing human review.

    Returns:
        Markdown-formatted summary string
    """
    items = get_items_needing_review()

    if not items:
        return "No items currently need human review."

    lines = ["## Items Needing Human Review\n"]

    # Separate previously viewed from new
    previously_viewed = [i for i in items if i.previously_viewed]
    new_items = [i for i in items if not i.previously_viewed]

    # Show previously viewed items first with follow-up prompt
    if previously_viewed:
        lines.append("### Previously Reviewed - Ready to Approve?\n")
        lines.append("*You've seen these before. Ready to approve or need changes?*\n")
        for item in previously_viewed[:5]:
            viewed_str = item.last_viewed_at.strftime("%Y-%m-%d") if item.last_viewed_at else "?"
            lines.append(
                f"- **{item.entity_type}** `{item.entity_id}`: {item.title_or_summary} *(viewed {viewed_str})*"
            )
        if len(previously_viewed) > 5:
            lines.append(f"- ... and {len(previously_viewed) - 5} more previously viewed")
        lines.append("")

    # Group new items by priority
    p1_items = [i for i in new_items if i.priority == 1]
    p2_items = [i for i in new_items if i.priority == 2]
    other_items = [i for i in new_items if i.priority > 2]

    if p1_items:
        lines.append("### Priority 1 (Critical) - New\n")
        for item in p1_items:
            lines.append(f"- **{item.entity_type}** `{item.entity_id}`: {item.title_or_summary}")
            lines.append(f"  - *{item.overview}*\n")

    if p2_items:
        lines.append("### Priority 2 (Important) - New\n")
        for item in p2_items:
            lines.append(f"- **{item.entity_type}** `{item.entity_id}`: {item.title_or_summary}")
            lines.append(f"  - *{item.overview}*\n")

    if other_items:
        lines.append(f"### Other ({len(other_items)} new items)\n")
        for item in other_items[:5]:
            lines.append(f"- **{item.entity_type}** `{item.entity_id}`: {item.title_or_summary}")
        if len(other_items) > 5:
            lines.append(f"- ... and {len(other_items) - 5} more")

    return "\n".join(lines)


def mark_goal_needs_human(goal_id: str, reason: str) -> None:
    """
    Mark a goal as needing human review.

    Args:
        goal_id: The goal ID
        reason: Why human review is needed
    """
    goals_path = REPO_ROOT / "agent-state/goals/top-level.yaml"
    goals = load_entities(goals_path, Goal)

    for goal in goals:
        if goal.id == goal_id:
            goal.status = GoalStatus.NEEDS_HUMAN
            goal.blocking_reason = reason
            goal.request_human_review(reason)
            break

    save_entities(goals_path, goals)


def mark_proposals_viewed(proposal_ids: list[str] | None = None) -> int:
    """
    Mark goal proposals as viewed by human.

    Args:
        proposal_ids: Specific IDs to mark, or None for all pending

    Returns:
        Number of proposals marked as viewed
    """
    proposals_path = REPO_ROOT / "agent-state/goal-proposals/pending.yaml"
    if not proposals_path.exists():
        return 0

    proposals = load_entities(proposals_path, GoalProposal)
    count = 0

    for prop in proposals:
        if prop.status == "proposed":
            if proposal_ids is None or prop.id in proposal_ids:
                prop.mark_human_viewed()
                count += 1

    save_entities(proposals_path, proposals)
    return count


def mark_goals_viewed(goal_ids: list[str]) -> int:
    """
    Mark goals as viewed by human.

    Args:
        goal_ids: Goal IDs to mark

    Returns:
        Number of goals marked as viewed
    """
    goals_path = REPO_ROOT / "agent-state/goals/top-level.yaml"
    if not goals_path.exists():
        return 0

    goals = load_entities(goals_path, Goal)
    count = 0

    for goal in goals:
        if goal.id in goal_ids:
            goal.mark_human_viewed()
            count += 1

    save_entities(goals_path, goals)
    return count


def get_previously_viewed_needing_approval() -> list[ReviewItem]:
    """
    Get items that human has previously viewed but not yet approved.

    These should prompt: "You previously reviewed X, is it good to go?"
    """
    items = get_items_needing_review()
    return [i for i in items if i.previously_viewed]
