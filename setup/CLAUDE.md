# Setup

Environment setup for this repository.

## Quick Start

```bash
./setup/setup.sh
```

## What It Does

1. **Loads `.env`** - Environment variables (API keys, secrets)
2. **Python deps** - Runs `uv sync` if `pyproject.toml` exists
3. **Node deps** - Runs `pnpm install` if `package.json` exists
4. **Pre-commit hooks** - Installs hooks if `.pre-commit-config.yaml` exists

## When To Run

- **First clone** - After cloning the repo
- **Deps changed** - After `pyproject.toml` or `package.json` changes
- **Env changed** - After modifying `.env`
- **Via UI** - ConfigPanel "Reset Environment" button (kills CC, runs setup, resumes)

## Pre-spawn Activation

When a Claude Code instance spawns in this repo, the backend automatically:
- Loads `.env` variables into the process
- Adds `.venv/bin` to PATH (if exists)
- Adds `node_modules/.bin` to PATH (if exists)
- Sets `VIRTUAL_ENV` (if `.venv` exists)

This is separate from full setup - it just activates the environment, doesn't install anything.

## Cross-Repo Pattern

All repos in `/repos/` follow this same pattern:
- `setup/setup.sh` - Full setup script
- `setup/CLAUDE.md` - This documentation
- `.env` - Environment variables (gitignored)

The backend handles pre-spawn activation uniformly across all repos.
