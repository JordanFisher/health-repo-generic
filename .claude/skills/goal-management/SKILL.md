---
name: goal-management
description: Manage goals and tasks in the health-repo hierarchy. Use to create, update, prioritize goals and tasks, or mark items complete.
---

# Goal & Task Management Skill

Manage goals and tasks in the health-repo hierarchy.

## Goals vs Tasks

**Goals** are persistent strategic objectives. They:
- Represent what we want to achieve
- Can remain active for weeks/months
- Form a hierarchy (parent/child relationships)
- Examples: "Reduce Cardiovascular Risk by 50%", "Optimize Methylation Pathway"

**Tasks** are concrete work items that advance goals. They:
- Have clear deliverables and end states
- Should be completable in hours to days
- Link to goals they advance
- Have priorities (P0-P3) and statuses (pending, in_progress, blocked, completed)
- Examples: "Write PCSK9i treatment proposal", "Research B vitamin dosing for their genetic variants"

## When to Use
- Creating new goals, sub-goals, or tasks
- Updating status (active, paused, completed, blocked)
- Modifying properties
- Navigating the hierarchy
- Prioritizing work

## View Goals & Tasks

```bash
# View all goals and tasks
uv run python scripts/show_goals_tasks.py

# Active items only
uv run python scripts/show_goals_tasks.py --active

# Specific goal tree
uv run python scripts/show_goals_tasks.py --goal 2511-7HS8z

# Tasks only
uv run python scripts/show_goals_tasks.py --tasks-only

# JSON export
uv run python scripts/show_goals_tasks.py --json
```

## Session Setup (Required)

Before creating any entities, initialize a session:
```python
from lib.session import init_session, get_provenance

# At the start of every conversation
session = init_session()
print(f"Session: {session.conversation_id}")
```

---

## Creating Goals

### Required Fields: provenance and provenance_why

**Every goal MUST have:**
1. `provenance` - Links to the conversation where this goal originated
2. `provenance_why` - Explains WHY this goal is being created RIGHT NOW

```python
from lib.create import create_goal
from lib.session import get_provenance

goal = create_goal(
    title="Optimize supplement timing for absorption",
    description="Research optimal timing and combinations for current supplement stack",

    # REQUIRED: Why are we creating this goal NOW?
    provenance_why="User noted potential interactions between B vitamins and minerals, need to optimize timing",

    # REQUIRED: Link to conversation context
    provenance=get_provenance("Extracted from supplement review during health planning session"),

    parent_id="2512-00002",  # Parent goal ID
    priority=2,              # 1 (highest) to 5
    tags=["supplements", "timing"],
)
print(f"Created goal: {goal.id}")
```

### provenance_why Guidelines

The `provenance_why` field answers: **"Why is this goal being created at this moment?"**

**Good provenance_why examples:**
- "User explicitly requested this goal during planning session"
- "Emerged as blocking question during cardiovascular brainstorming"
- "Identified as critical dependency when analyzing supplement interactions"
- "Split from parent goal 2511-00003 which was too broad"
- "Accepting goal proposal 2511-xyz after user review"

**Bad provenance_why examples:**
- "Because it's important" (not specific to why NOW)
- "Needed for the project" (doesn't explain trigger)
- "" (empty - never leave blank)

**The pattern:** [Trigger event] + [Context that led to this goal]

### provenance Guidelines

The `provenance` field (via `get_provenance()`) captures:
- Which conversation this came from
- A summary of the context
- Path to the full conversation log

```python
# Good context summaries:
get_provenance("Discussed during cardiovascular intervention comparison")
get_provenance("User pasted notes about supplement stack")
get_provenance("Follow-up from second opinion on <topic> treatment")
```

## Load and Modify Goals
```python
from pathlib import Path
from lib.entities.goal import Goal
from lib.storage.yaml_store import load_entities, save_entities

# Load goals
goals_path = Path("agent-state/goals/top-level.yaml")
goals = load_entities(goals_path, Goal)

# Find and modify
goal = next(g for g in goals if g.id == "2511-00002")
goal.block("Waiting for throughput analysis")

# Save
save_entities(goals_path, goals)
```

## Complete a Goal
```python
goal = next(g for g in goals if g.id == "some-id")
goal.complete()
save_entities(goals_path, goals)
```

## Local Goals
For brainstorming directories, use local goals files:
```python
from lib.session import get_provenance

local_path = Path("brainstorming/cardiovascular/local-goals.yaml")
goal = create_goal(
    title="Analyze statin alternatives",
    description="Compare statin options for residual risk after PCSK9i",
    provenance_why="Statin selection identified as key decision point during CV planning",
    provenance=get_provenance("Part of cardiovascular risk reduction exploration"),
    parent_id="2512-00002",
    local_file=local_path,
)
```

---

## Creating Tasks

Tasks are concrete work items with clear deliverables.

```python
from lib.create import create_task
from lib.entities.task import TaskPriority
from lib.session import get_provenance

task = create_task(
    title="Write FEOL Process Integration proposal",
    description="Document the full FEOL process flow with equipment requirements",

    # REQUIRED: What does "done" look like?
    deliverable="Proposal.md with complete FEOL process flow, equipment list, and cost estimates",

    # REQUIRED: Provenance
    provenance=get_provenance("Gap analysis identified FEOL as 40% coverage"),
    provenance_why="Second opinion review of V1 identified missing FEOL detail as critical gap",

    goal_id="2511-7HS8z",        # Goal this task advances
    priority=TaskPriority.P1,     # P0=critical, P1=high, P2=medium, P3=low
    tags=["feol", "process"],
)
print(f"Created task: {task.id}")
```

### Task Priority Levels

| Priority | Meaning | Timeframe |
|----------|---------|-----------|
| P0 | Critical blocker | Must be done immediately |
| P1 | High priority | This week |
| P2 | Medium priority | This month |
| P3 | Low priority | When time allows |

### Task Status Transitions

```python
from lib.create import update_task, get_tasks
from lib.entities.task import TaskStatus

# Get active tasks
tasks = get_tasks(goal_id="2511-7HS8z")

# Start working on a task
update_task("2512-xxxxx", status=TaskStatus.IN_PROGRESS)

# Block a task
update_task("2512-xxxxx",
    status=TaskStatus.BLOCKED,
    blocking_reason="Waiting for the next lab draw")

# Complete a task
update_task("2512-xxxxx",
    status=TaskStatus.COMPLETED,
    completion_notes="Proposal written and reviewed, see proposals/2512-yyyyy/")

# Cancel a task
update_task("2512-xxxxx", status=TaskStatus.CANCELLED)
```

### Task Dependencies

Tasks can be blocked by other tasks:

```python
task = create_task(
    title="Validate <intervention> response",
    description="Track lipid panel changes after starting PCSK9i therapy",
    deliverable="Lipid panel results at 4 and 8 weeks post-initiation",
    provenance=get_provenance("Treatment planning session"),
    provenance_why="LDL response is critical for treatment plan validation",
    goal_id="2512-00002",
    priority=TaskPriority.P2,
    blocked_by=["2512-aaaaa"],  # Must complete this task first
)
```

### Querying Tasks

```python
from lib.create import get_tasks
from lib.entities.task import TaskStatus, TaskPriority

# All active tasks for a goal
tasks = get_tasks(goal_id="2511-7HS8z")

# Only P0/P1 tasks
urgent = get_tasks(priority=TaskPriority.P0)
high_priority = get_tasks(priority=TaskPriority.P1)

# In-progress tasks
in_progress = get_tasks(status=TaskStatus.IN_PROGRESS)

# Include completed tasks
all_tasks = get_tasks(include_completed=True)
```

---

## Goal Prioritization Strategy

When choosing between multiple active goals, prioritize by:
* Iterate on a plan/proposal first (often this is hard!)
* Validate in software simulations next
* Validate in small-scale experiments next
* Scale up to larger experiments and then productionization next
* Focus on industrialization and cost reduction last
* 2511-00001 is our primary goal and should always be P1
* Focus on what's most critical path to overall success

## Task Prioritization Strategy

When prioritizing tasks:
1. **P0 tasks first** - These are blockers; drop everything
2. **Tasks blocking others** - Unblock downstream work
3. **Tasks for active goals** - Focus on what we're actually pursuing
4. **High-confidence tasks** - Do certain work before speculative work
5. **Quick wins** - If two tasks are similar priority, do the faster one first

## Active Goals

Most goals should NOT be active. Only a few should be active at any time (1-3).

## Important

- **Always set provenance_why** - This is how we maintain institutional memory
- **Always use get_provenance()** - This links entities to conversations
- Never manually edit YAML files - use the create/update functions
- Goals require human confirmation to complete (except brainstorm/proposal goals)
- Use `create_goal_proposal()` to propose goals for later review
- After modifying goals, run agent-synthesis to rebuild CLAUDE.md
- Tasks should have clear deliverables - if you can't define "done", it's probably a goal

## Help With Goal/Task Management

If the user needs help managing goals and tasks:
1. Run `uv run python scripts/show_goals_tasks.py --active` to see current state
2. Review all active goals and their tasks
3. Suggest what to make active/inactive, priority changes, completions
4. Identify gaps - goals without tasks, tasks without clear deliverables
5. Always explain reasoning and ask for confirmation before making changes
