"""User observation tracking for running notes.

This module provides consistent, timestamped logging of health observations,
symptoms, and test results to the appropriate running note.

Usage:
    from lib.observations import log_observation, get_running_note_for_topic

    # Log a symptom
    log_observation(
        topic="cardiovascular",
        title="Heart palpitations after coffee",
        observation="Noticed PVCs about 30 minutes after second cup of coffee",
        context="Had 24g pour-over instead of usual 19g",
        severity=3,
        action="Will reduce back to 19g",
    )

    # Log a test result
    log_observation(
        topic="cardiovascular",
        title="Blood pressure check",
        observation="BP was 118/76",
        context="Morning, fasted, after 10 min rest",
        tags=["vitals", "BP"],
    )
"""

from datetime import datetime
from pathlib import Path
from typing import Literal

REPO_ROOT = Path(__file__).parent.parent
RUNNING_NOTES_DIR = REPO_ROOT / "running-notes"

# Map topics to running note directories
TOPIC_MAP = {
    # Cardiovascular
    "cardiovascular": "cardiovascular",
    "heart": "cardiovascular",
    "cv": "cardiovascular",
    "blood_pressure": "cardiovascular",
    "bp": "cardiovascular",
    "cholesterol": "cardiovascular",
    "ldl": "cardiovascular",
    "hdl": "cardiovascular",
    "lpa": "cardiovascular",
    "lipids": "cardiovascular",
    "palpitations": "cardiovascular",
    # PCSK9i
    # Gut health
    "gut": "gut_health",
    "gut_health": "gut_health",
    "ibs": "gut_health",
    "digestion": "gut_health",
    "stool": "gut_health",
    "diarrhea": "gut_health",
    "gerd": "gut_health",
    "stomach": "gut_health",
    "food_sensitivity": "gut_health",
    # Methylation
    "methylation": "methylation",
    "homocysteine": "methylation",
    "b_vitamins": "methylation",
    "folate": "methylation",
    "b12": "methylation",
    # Supplement stack
    "supplements": "supplement_stack",
    "supplement_stack": "supplement_stack",
    "vitamins": "supplement_stack",
    "minerals": "supplement_stack",
    "stack": "supplement_stack",
    # Mood, motivation & energy
    "energy": "mood_motivation_energy",
    "motivation": "mood_motivation_energy",
    "mood": "mood_motivation_energy",
    "dopamine": "mood_motivation_energy",
    "drive": "mood_motivation_energy",
    "mental": "mood_motivation_energy",
    # Neurological / migraines
    "migraines": "neurological",
    "migraine": "neurological",
    "neurological": "neurological",
    "headache": "neurological",
    # Sleep
    "sleep": "sleep",
    # Exercise
    "exercise": "exercise_fitness",
    "fitness": "exercise_fitness",
    # General/misc
    "general": "health_repo_meta",
}


def get_running_note_for_topic(topic: str) -> Path | None:
    """
    Find the running note directory for a given topic.

    Args:
        topic: Topic keyword (e.g., "cardiovascular", "gut", "sleep")

    Returns:
        Path to the running note directory, or None if not found
    """
    normalized = topic.lower().replace("-", "_").replace(" ", "_")

    # Check topic map
    if normalized in TOPIC_MAP:
        semantic_name = TOPIC_MAP[normalized]
    else:
        semantic_name = normalized

    # Find matching directory
    for dir_path in RUNNING_NOTES_DIR.iterdir():
        if dir_path.is_dir() and semantic_name in dir_path.name:
            return dir_path

    return None


def _ensure_observations_file(note_dir: Path) -> Path:
    """Create user_observations.md if it doesn't exist."""
    obs_path = note_dir / "user_observations.md"

    if not obs_path.exists():
        # Get the topic name from directory
        topic_name = note_dir.name.split("-", 2)[-1].replace("_", " ").title()

        template = f"""# {topic_name} - User Observations & Timeline

**Purpose:** Track personal observations, symptoms, test results, and changes over time. Each entry should be timestamped.

---

## Format Guide
```
### [YYYY-MM-DD] Entry Title
- **Observation:** What you noticed
- **Context:** What might have caused it (diet, sleep, stress, supplements)
- **Severity:** 1-10 scale if applicable
- **Action taken:** What you did about it
- **Outcome:** What happened
- **Tags:** #tag1 #tag2
```

---

## Timeline

"""
        obs_path.write_text(template)

    return obs_path


def log_observation(
    topic: str,
    title: str,
    observation: str,
    context: str = "",
    severity: int | None = None,
    action: str = "",
    outcome: str = "",
    tags: list[str] | None = None,
    date: str | None = None,
) -> tuple[bool, str]:
    """
    Log an observation to the appropriate running note.

    Args:
        topic: Topic keyword (e.g., "cardiovascular", "gut", "sleep")
        title: Short title for the entry
        observation: What was observed
        context: What might have caused it
        severity: 1-10 scale (optional)
        action: What action was taken
        outcome: What happened as a result
        tags: List of tags (without #)
        date: Date string (YYYY-MM-DD), defaults to today

    Returns:
        Tuple of (success, message)
    """
    note_dir = get_running_note_for_topic(topic)

    if note_dir is None:
        return False, f"No running note found for topic: {topic}"

    obs_path = _ensure_observations_file(note_dir)

    # Format the entry
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    entry_lines = [f"\n### [{date}] {title}"]
    entry_lines.append(f"- **Observation:** {observation}")

    if context:
        entry_lines.append(f"- **Context:** {context}")

    if severity is not None:
        entry_lines.append(f"- **Severity:** {severity}/10")

    if action:
        entry_lines.append(f"- **Action taken:** {action}")

    if outcome:
        entry_lines.append(f"- **Outcome:** {outcome}")

    if tags:
        tag_str = " ".join(f"#{t}" for t in tags)
        entry_lines.append(f"- **Tags:** {tag_str}")

    entry_lines.append("")  # Blank line after entry

    # Append to file
    with open(obs_path, "a") as f:
        f.write("\n".join(entry_lines))

    return True, f"Logged to {obs_path.relative_to(REPO_ROOT)}"


def log_test_result(
    topic: str,
    test_name: str,
    result: str,
    reference_range: str = "",
    notes: str = "",
    date: str | None = None,
) -> tuple[bool, str]:
    """
    Log a test result to the appropriate running note.

    Args:
        topic: Topic keyword
        test_name: Name of the test (e.g., "LDL", "Blood Pressure")
        result: The result value
        reference_range: Normal/optimal range
        notes: Additional notes
        date: Date string (YYYY-MM-DD), defaults to today

    Returns:
        Tuple of (success, message)
    """
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    observation = f"{result}"
    if reference_range:
        observation += f" (reference: {reference_range})"

    return log_observation(
        topic=topic,
        title=f"{test_name} result",
        observation=observation,
        context=notes,
        tags=["lab_result", test_name.lower().replace(" ", "_")],
        date=date,
    )


def log_medication_change(
    topic: str,
    medication: str,
    change_type: Literal["start", "stop", "adjust"],
    dose: str = "",
    reason: str = "",
    date: str | None = None,
) -> tuple[bool, str]:
    """
    Log a medication or supplement change.

    Args:
        topic: Topic keyword
        medication: Name of medication/supplement
        change_type: "start", "stop", or "adjust"
        dose: Dosage information
        reason: Why the change was made
        date: Date string (YYYY-MM-DD), defaults to today

    Returns:
        Tuple of (success, message)
    """
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    title = f"{change_type.title()} {medication}"
    observation = f"{change_type.title()}ed {medication}"
    if dose:
        observation += f" at {dose}"

    return log_observation(
        topic=topic,
        title=title,
        observation=observation,
        context=reason,
        tags=["medication_change", change_type],
        date=date,
    )


def get_all_running_notes() -> list[dict]:
    """
    Get list of all running notes with their observation file status.

    Returns:
        List of dicts with note info
    """
    notes = []
    for dir_path in sorted(RUNNING_NOTES_DIR.iterdir()):
        if dir_path.is_dir() and not dir_path.name.startswith("."):
            obs_path = dir_path / "user_observations.md"
            notes.append(
                {
                    "directory": dir_path.name,
                    "semantic_name": dir_path.name.split("-", 2)[-1]
                    if "-" in dir_path.name
                    else dir_path.name,
                    "has_observations": obs_path.exists(),
                    "observations_path": str(obs_path.relative_to(REPO_ROOT))
                    if obs_path.exists()
                    else None,
                }
            )
    return notes


if __name__ == "__main__":
    # List all running notes and their observation file status
    print("Running Notes Status:")
    print("-" * 60)
    for note in get_all_running_notes():
        status = "✓" if note["has_observations"] else "✗"
        print(
            f"{status} {note['semantic_name']}: {note['observations_path'] or 'no observations file'}"
        )
