---
purpose: Define coding standards for Health-Repo
related_goals: []
status: active
---

# Code Style Guide

## Python

### Type Hints
- **All functions must have type hints** for parameters and return values
- Use `Optional[T]` for nullable types
- Use `list[T]` not `List[T]` (Python 3.9+ syntax)
- Use `dict[K, V]` not `Dict[K, V]`

### Strong Typing Over Generic Types
**Prefer typed dataclasses/Pydantic models over generic `dict` and `list[dict]`.**

```python
# BAD - loses type safety, no IDE support, easy to typo keys
def process_items(items: list[dict]) -> dict:
    for item in items:
        name = item.get("name")  # What keys exist? What types?
    return {"result": "???"}

# GOOD - type safe, IDE autocomplete, validated at boundaries
@dataclass
class Item:
    name: str
    value: int

class ProcessResult(BaseModel):
    result: str
    count: int

def process_items(items: list[Item]) -> ProcessResult:
    for item in items:
        name = item.name  # IDE knows this exists and is str
    return ProcessResult(result="done", count=len(items))
```

**When to use `dict`:**
- Truly dynamic data (user-provided JSON, external API responses)
- Temporary intermediate structures within a single function
- Migration/compatibility code (should be isolated, see `migrate_meta.py`)

**Exception:** The `migrate_meta.py` script intentionally uses raw yaml/dict
to read files that don't match the current schema. This is the ONE exception -
all other code should use typed loaders.

### Pydantic
- All data models inherit from Pydantic `BaseModel` or our `BaseEntity`
- Use `Field()` for defaults, validation, and documentation
- Validate at I/O boundaries using `model_validate()`
- Export to dict with `model_dump(mode="json")` for serialization

### Imports
- Standard library first, then third-party, then local
- Use absolute imports: `from lib.entities.goal import Goal`
- Ruff handles import sorting automatically

### Naming
- `snake_case` for functions, variables, modules
- `PascalCase` for classes
- `SCREAMING_SNAKE_CASE` for constants
- Prefix private functions/methods with `_`

### Error Handling
- Create specific exception classes for domain errors
- Inherit from `Exception` with descriptive names
- Include relevant context in exception messages

### File Organization
- One main class per file for entities
- Group related utilities in single modules
- Keep files under ~300 lines; split if larger

## Formatting

### Ruff Configuration
The project uses Ruff for linting and formatting:
- Line length: 100 characters
- Quote style: double quotes
- Indent: 4 spaces

Run formatting:
```bash
uv run ruff format .
```

Run linting:
```bash
uv run ruff check . --fix
```

## Documentation

### Docstrings
- Use Google-style docstrings
- Document public functions and classes
- Include Args, Returns, Raises sections as appropriate
- Keep docstrings concise

```python
def create_goal(title: str, parent_id: Optional[str] = None) -> Goal:
    """
    Create a new goal entity.

    Args:
        title: The goal title
        parent_id: ID of parent goal, or None for top-level

    Returns:
        The created Goal entity

    Raises:
        ValidationError: If parent_id doesn't exist
    """
```

### Comments
- Prefer self-documenting code over comments
- Use comments for "why", not "what"
- Keep comments up to date with code changes

## API Model Configuration

### Never Hardcode Model Names
**All model names must come from `api_config.yaml` via the `lib.api_config` module.**

```python
# BAD - hardcoded model names
model = genai.GenerativeModel("gemini-2.5-flash")
client.models.generate_content(model="gemini-2.0-flash-exp-image-generation", ...)

# GOOD - use api_config
from lib.api_config import get_model_config

model_config = get_model_config("fast")
model = genai.GenerativeModel(model_config.model)

image_config = get_model_config("image_generation")
client.models.generate_content(model=image_config.model, ...)
```

### Available Model Roles
Configure models in `api_config.yaml` under the `models:` section:

| Role | Purpose | When to Use |
|------|---------|-------------|
| `primary` | Main reasoning/coding | Complex analysis, code generation |
| `critic` | External critique | Second opinion reviews (uses Gemini) |
| `fast` | Quick/cheap tasks | Summarization, selection, simple queries |
| `image` | Image understanding | Vision/multimodal tasks |
| `image_generation` | Creating images | Diagram generation |
| `embedding` | Vector embeddings | Search and similarity |

### Always Use the Latest, Biggest Model
**Default to the largest, most capable model available.** Quality > cost.

**IMPORTANT: Models are updated frequently beyond the agent's knowledge cutoff.**
- **Always check `api_config.yaml`** for current model names before writing code
- **Never assume model names** based on training data - new models like `gemini-3-pro` may exist
- **The api_config.yaml is the source of truth** for what models are available and configured
- If unsure about a model name, read `api_config.yaml` first

When updating `api_config.yaml`:
- Always use the newest model version (e.g., `gemini-3-pro` over `gemini-2.5-pro`)
- Always use the largest tier (e.g., `pro` over `flash`)
- Only use smaller models if there's a specific technical reason (rate limits, latency requirements)

Role guidelines:
- `primary`: Best Claude model for reasoning/coding
- `critic`: Best Gemini model for external critique
- `fast`: Still use the best model - quality matters even for "simple" tasks
- `image`/`image_generation`: Best vision/generation model available

### Enforcement
Search for hardcoded model patterns before committing:
```bash
# Should return no results in lib/ or scripts/
rg "gemini-[0-9]" lib/ scripts/
rg "claude-[a-z]+-[0-9]" lib/ scripts/
```

Any direct model name strings like `"gemini-2.5-flash"` or `"claude-sonnet-4-20250514"`
in code (not config files) is a bug.

## Testing

- Use pytest for all tests
- Name test files `test_*.py`
- Name test functions `test_*`
- Use fixtures for common setup
- Test file location mirrors source: `tests/lib/entities/test_goal.py`

## Python Instead of Bash
- Prefer Python scripts for automation over bash scripts
- Only use bash scripts for very simple tasks (e.g., single command invocations where you want to memorialize settings)