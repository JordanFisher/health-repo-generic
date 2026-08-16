#!/bin/bash
# Setup script for health-repo
# Run this after cloning, or when dependencies change, or via ConfigPanel "Reset Environment"

set -e  # Exit on error
cd "$(dirname "$0")/.."  # Go to repo root

echo "=== health-repo setup ==="

# Load .env if exists
if [ -f .env ]; then
    echo "Loading .env..."
    set -a
    source .env
    set +a
fi

# Python setup (uv)
if [ -f pyproject.toml ]; then
    echo "Setting up Python environment..."
    if command -v uv &> /dev/null; then
        uv sync
        echo "Python deps installed via uv"
    else
        echo "Warning: uv not found, skipping Python setup"
    fi
fi

# Node setup (pnpm)
if [ -f package.json ]; then
    echo "Setting up Node environment..."
    if command -v pnpm &> /dev/null; then
        pnpm install
        echo "Node deps installed via pnpm"
    elif command -v npm &> /dev/null; then
        npm install
        echo "Node deps installed via npm"
    else
        echo "Warning: pnpm/npm not found, skipping Node setup"
    fi
fi

# Pre-commit hooks
if [ -f .pre-commit-config.yaml ]; then
    if [ ! -f .git/hooks/pre-commit ]; then
        echo "Installing pre-commit hooks..."
        if command -v pre-commit &> /dev/null; then
            pre-commit install
            echo "Pre-commit hooks installed"
        else
            echo "Warning: pre-commit not found, skipping hook setup"
        fi
    else
        echo "Pre-commit hooks already installed"
    fi
fi

echo "=== Setup complete ==="
