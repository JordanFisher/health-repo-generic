#!/usr/bin/env python3
"""Tri-Brainstorm System for Health-Repo.

Gets brainstorming ideas from Claude, GPT, and Gemini in parallel, then has
Claude synthesize the combined insights.

This is a wrapper around tri_review.py with brainstorm-appropriate defaults.

Usage:
    # Brainstorm on a document
    uv run python scripts/tri_brainstorm.py brainstorms/2602-xxxxx/README.md

    # Brainstorm with custom prompt
    uv run python scripts/tri_brainstorm.py document.md --prompt "What supplements target <biomarker>?"

    # Brainstorm with prompt from file
    uv run python scripts/tri_brainstorm.py document.md --prompt-file prompts/explore.md

    # Just provide context
    uv run python scripts/tri_brainstorm.py document.md --context "MCAS hypothesis"
"""

import argparse
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.tri_review import run_tri_review

# Default health-focused brainstorming prompt
DEFAULT_BRAINSTORM_PROMPT = """You are a creative health research partner brainstorming ideas \
related to the document below. The user's full profile -- conditions, biomarkers, and genetic \
variants -- is in PROFILE.md. It is specific enough that the non-obvious connections between \
systems are often where the value is.

Your task is to:
1. **Identify non-obvious benefits** - What second and third-order effects might this enable? \
How might it affect OTHER systems in the user's body?
2. **Find connections** - How does this relate to the user's other conditions? \
(cardiovascular, methylation, gut, autonomic, histamine)
3. **Propose extensions** - What else becomes possible if this works? What synergies exist \
with their current stack?
4. **Identify risks and mitigations** - What could go wrong given their specific profile? \
Drug/supplement interactions?
5. **Suggest experiments** - What biomarkers or symptoms should we track to validate?
6. **Think outside the box** - Are there unconventional approaches? Repurposed medications? \
Emerging research?

Be creative and think beyond standard clinical guidelines. Quantity of ideas is valuable — \
we'll filter later. For each idea, briefly explain WHY it's interesting for the user's \
specific profile and cite evidence level (A/B/C/M/D/E) where applicable.
"""


def main():
    parser = argparse.ArgumentParser(
        description="Run tri-brainstorm on a health document (Claude + GPT + Gemini -> synthesis)"
    )
    parser.add_argument("file", help="Path to document to brainstorm on")
    parser.add_argument(
        "--prompt", "-p", help="Custom brainstorming prompt (default: health exploration)"
    )
    parser.add_argument("--prompt-file", "-f", help="Path to file containing custom prompt")
    parser.add_argument("--context", "-c", help="Context about the document (defaults to filename)")
    parser.add_argument("--output", "-o", help="Output directory for results")
    parser.add_argument(
        "--dry-run", "-n", action="store_true", help="Output results without saving files"
    )

    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: File not found: {args.file}", file=sys.stderr)
        sys.exit(1)

    # Determine prompt
    prompt = args.prompt
    prompt_file = args.prompt_file

    # If neither custom prompt nor file provided, use default
    if not prompt and not prompt_file:
        prompt = DEFAULT_BRAINSTORM_PROMPT

    run_tri_review(
        args.file,
        context=args.context,
        output_dir=args.output,
        dry_run=args.dry_run,
        custom_prompt=prompt,
        custom_prompt_file=prompt_file,
        mode="synthesis",
    )


if __name__ == "__main__":
    main()
