"""Unit tests for local_search.py."""

import json

# Import the module under test
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from scripts.local_search import (
    build_item_index,
    filter_by_tags,
    format_items_for_prompt,
    load_brainstorms,
    load_goals,
    load_insights,
    load_proposals,
)


class TestFilterByTags:
    """Tests for tag filtering."""

    def test_filter_empty_tags_returns_all(self):
        items = [
            {"id": "1", "tags": ["a", "b"]},
            {"id": "2", "tags": ["c"]},
        ]
        result = filter_by_tags(items, [], "or")
        assert len(result) == 2

    def test_filter_or_mode_any_match(self):
        items = [
            {"id": "1", "tags": ["diet", "sleep"]},
            {"id": "2", "tags": ["sleep"]},
            {"id": "3", "tags": ["diet"]},
        ]
        result = filter_by_tags(items, ["diet"], "or")
        assert len(result) == 2
        assert result[0]["id"] == "1"
        assert result[1]["id"] == "3"

    def test_filter_or_mode_multiple_tags(self):
        items = [
            {"id": "1", "tags": ["diet"]},
            {"id": "2", "tags": ["sleep"]},
            {"id": "3", "tags": ["other"]},
        ]
        result = filter_by_tags(items, ["diet", "sleep"], "or")
        assert len(result) == 2

    def test_filter_and_mode_all_required(self):
        items = [
            {"id": "1", "tags": ["diet", "sleep"]},
            {"id": "2", "tags": ["diet"]},
            {"id": "3", "tags": ["sleep"]},
        ]
        result = filter_by_tags(items, ["diet", "sleep"], "and")
        assert len(result) == 1
        assert result[0]["id"] == "1"

    def test_filter_case_insensitive(self):
        items = [
            {"id": "1", "tags": ["Diet", "Sleep"]},
        ]
        result = filter_by_tags(items, ["diet", "sleep"], "and")
        assert len(result) == 1

    def test_filter_no_matches(self):
        items = [
            {"id": "1", "tags": ["a"]},
            {"id": "2", "tags": ["b"]},
        ]
        result = filter_by_tags(items, ["x", "y"], "or")
        assert len(result) == 0


class TestFormatItemsForPrompt:
    """Tests for formatting items for the prompt."""

    def test_format_goals(self):
        goals = [
            {
                "id": "g1",
                "title": "Test Goal",
                "description": "A test",
                "tags": ["test"],
                "status": "active",
            }
        ]
        formatted, count = format_items_for_prompt(goals, [], [], [])
        assert count == 1
        assert "g1" in formatted
        assert "Test Goal" in formatted
        assert "goal" in formatted.lower()

    def test_format_insights(self):
        insights = [
            {"id": "i1", "content": "Test insight content", "tags": ["test"], "confidence": 8}
        ]
        formatted, count = format_items_for_prompt([], insights, [], [])
        assert count == 1
        assert "i1" in formatted
        assert "Test insight content" in formatted

    def test_format_proposals(self):
        proposals = [
            {
                "id": "p1",
                "path": "proposals/test/proposal.md",
                "summary": "Test summary",
                "search_index": ["test"],
                "tags": [],
            }
        ]
        formatted, count = format_items_for_prompt([], [], proposals, [])
        assert count == 1
        assert "p1" in formatted
        assert "Test summary" in formatted

    def test_format_mixed_items(self):
        goals = [{"id": "g1", "title": "Goal", "description": "", "tags": [], "status": ""}]
        insights = [{"id": "i1", "content": "Insight", "tags": [], "confidence": 5}]
        formatted, count = format_items_for_prompt(goals, insights, [], [])
        assert count == 2
        assert "[1]" in formatted
        assert "[2]" in formatted

    def test_format_empty(self):
        formatted, count = format_items_for_prompt([], [], [], [])
        assert count == 0
        assert formatted == ""


class TestBuildItemIndex:
    """Tests for building the item index."""

    def test_index_sequential_numbering(self):
        goals = [{"id": "g1"}]
        insights = [{"id": "i1"}]
        proposals = [{"id": "p1"}]
        brainstorms = [{"id": "b1"}]

        index = build_item_index(goals, insights, proposals, brainstorms)

        assert len(index) == 4
        assert index[1]["type"] == "goal"
        assert index[2]["type"] == "insight"
        assert index[3]["type"] == "proposal"
        assert index[4]["type"] == "brainstorm"

    def test_index_data_preserved(self):
        goals = [{"id": "g1", "title": "Test"}]
        index = build_item_index(goals, [], [], [])

        assert index[1]["data"]["title"] == "Test"


class TestLoadFunctions:
    """Tests for loading data from files."""

    def test_load_goals_missing_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.local_search.REPO_ROOT", tmp_path)
        result = load_goals()
        assert result == []

    def test_load_insights_missing_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.local_search.REPO_ROOT", tmp_path)
        result = load_insights()
        assert result == []

    def test_load_proposals_missing_dir(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.local_search.REPO_ROOT", tmp_path)
        result = load_proposals()
        assert result == []

    def test_load_brainstorms_missing_dir(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.local_search.REPO_ROOT", tmp_path)
        result = load_brainstorms()
        assert result == []

    def test_load_goals_with_data(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.local_search.REPO_ROOT", tmp_path)

        goals_dir = tmp_path / "agent-state" / "goals"
        goals_dir.mkdir(parents=True)
        goals_file = goals_dir / "top-level.yaml"
        goals_file.write_text(yaml.dump([{"id": "g1", "title": "Test"}]))

        result = load_goals()
        assert len(result) == 1
        assert result[0]["id"] == "g1"

    def test_load_insights_with_data(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.local_search.REPO_ROOT", tmp_path)

        insights_dir = tmp_path / "agent-state" / "insights"
        insights_dir.mkdir(parents=True)
        insights_file = insights_dir / "log.jsonl"
        insights_file.write_text(json.dumps({"id": "i1", "content": "Test"}) + "\n")

        result = load_insights()
        assert len(result) == 1
        assert result[0]["id"] == "i1"

    def test_load_proposals_with_data(self, tmp_path, monkeypatch):
        monkeypatch.setattr("scripts.local_search.REPO_ROOT", tmp_path)

        proposals_dir = tmp_path / "proposals" / "2511-xxxxx-test"
        proposals_dir.mkdir(parents=True)
        meta_file = proposals_dir / "proposal.meta.yaml"
        meta_file.write_text(
            yaml.dump(
                {
                    "summary": "Test summary",
                    "search_index": ["test"],
                    "tags": ["tag1"],
                }
            )
        )

        result = load_proposals()
        assert len(result) == 1
        assert result[0]["summary"] == "Test summary"
        assert result[0]["type"] == "proposal"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
