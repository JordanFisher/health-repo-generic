"""YAML storage layer for Health-Repo entities."""

import json
from pathlib import Path
from typing import TypeVar

import yaml
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


def load_entity(path: Path, entity_class: type[T]) -> T:
    """Load a single entity from YAML file."""
    with open(path) as f:
        data = yaml.safe_load(f)
    return entity_class.model_validate(data)


def save_entity(path: Path, entity: BaseModel) -> None:
    """Save entity to YAML file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        yaml.dump(entity.model_dump(mode="json"), f, default_flow_style=False, sort_keys=False)


def load_entities(path: Path, entity_class: type[T]) -> list[T]:
    """Load list of entities from YAML file."""
    if not path.exists():
        return []
    with open(path) as f:
        data = yaml.safe_load(f) or []
    return [entity_class.model_validate(item) for item in data]


def save_entities(path: Path, entities: list[BaseModel]) -> None:
    """Save list of entities to YAML file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        yaml.dump(
            [e.model_dump(mode="json") for e in entities],
            f,
            default_flow_style=False,
            sort_keys=False,
        )


def append_jsonl(path: Path, entity: BaseModel) -> None:
    """Append entity to JSONL file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(entity.model_dump(mode="json")) + "\n")


def load_jsonl(path: Path, entity_class: type[T]) -> list[T]:
    """Load entities from JSONL file."""
    if not path.exists():
        return []
    entities = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                data = json.loads(line)
                entities.append(entity_class.model_validate(data))
    return entities
