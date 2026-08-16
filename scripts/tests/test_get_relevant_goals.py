"""Unit tests for get_relevant_goals.py."""

# Import the module under test
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from scripts.get_relevant_goals import (
    format_goals_for_prompt,
    load_all_goals,
)


class TestLoadAllGoals:
    """Tests for loading goals."""

    def test_load_missing_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.get_relevant_goals.REPO_ROOT", tmp_path)
        result = load_all_goals()
        assert result == []

    def test_load_empty_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.get_relevant_goals.REPO_ROOT", tmp_path)

        goals_dir = tmp_path / "agent-state" / "goals"
        goals_dir.mkdir(parents=True)
        goals_file = goals_dir / "top-level.yaml"
        goals_file.write_text("")

        result = load_all_goals()
        assert result == []

    def test_load_with_data(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.get_relevant_goals.REPO_ROOT", tmp_path)

        goals_dir = tmp_path / "agent-state" / "goals"
        goals_dir.mkdir(parents=True)
        goals_file = goals_dir / "top-level.yaml"
        goals_file.write_text(
            yaml.dump(
                [
                    {"id": "g1", "title": "Goal 1", "description": "First goal"},
                    {"id": "g2", "title": "Goal 2", "description": "Second goal"},
                ]
            )
        )

        result = load_all_goals()
        assert len(result) == 2
        assert result[0]["id"] == "g1"
        assert result[1]["id"] == "g2"


class TestFormatGoalsForPrompt:
    """Tests for formatting goals."""

    def test_format_single_goal(self):
        goals = [
            {
                "id": "g1",
                "title": "Test Goal",
                "description": "A test goal",
                "status": "active",
                "priority": 1,
                "tags": ["test", "demo"],
            }
        ]

        formatted = format_goals_for_prompt(goals)

        assert "[1]" in formatted
        assert "g1" in formatted
        assert "Test Goal" in formatted
        assert "A test goal" in formatted
        assert "active" in formatted
        assert "test, demo" in formatted

    def test_format_multiple_goals(self):
        goals = [
            {
                "id": "g1",
                "title": "Goal 1",
                "description": "",
                "status": "",
                "priority": 1,
                "tags": [],
            },
            {
                "id": "g2",
                "title": "Goal 2",
                "description": "",
                "status": "",
                "priority": 2,
                "tags": [],
            },
        ]

        formatted = format_goals_for_prompt(goals)

        assert "[1]" in formatted
        assert "[2]" in formatted
        assert "g1" in formatted
        assert "g2" in formatted

    def test_format_goal_with_parent(self):
        goals = [
            {
                "id": "g1",
                "title": "Child Goal",
                "description": "",
                "status": "",
                "priority": 1,
                "tags": [],
                "parent_id": "g0",
            }
        ]

        formatted = format_goals_for_prompt(goals)

        assert "Parent: g0" in formatted

    def test_format_empty_goals(self):
        formatted = format_goals_for_prompt([])
        assert formatted == ""


class TestIntegration:
    """Integration tests (require mocking Claude)."""

    def test_get_relevant_goals_empty_sync(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.get_relevant_goals.REPO_ROOT", tmp_path)

        from scripts.get_relevant_goals import get_relevant_goals_sync

        results = get_relevant_goals_sync(context="test")
        assert results == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
