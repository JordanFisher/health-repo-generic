#!/usr/bin/env python3
"""Diagram generation CLI - create technical diagrams using AI.

This script generates diagrams through AI:
- SVG mode: Generate SVG candidates, render, select best
- Direct mode: Generate images directly (faster)

Usage:
    # SVG mode (default)
    uv run python scripts/diagram_gen.py "Process flow diagram" --name "flow"

    # Direct image mode (faster)
    uv run python scripts/diagram_gen.py "Chiplet stack diagram" --name "stack" --mode direct

    # Customize candidate count
    uv run python scripts/diagram_gen.py "..." --name "test" -n 2
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def main():
    parser = argparse.ArgumentParser(
        description="Generate technical diagrams using AI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s "Decision flow for statin escalation" --name statin-flow
  %(prog)s "Chiplet stack" --name stack --mode direct
  %(prog)s "System diagram" --name test -n 2
        """,
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        help="Detailed description of the diagram to generate",
    )
    parser.add_argument(
        "--file",
        "-f",
        type=Path,
        help="Read prompt from a file instead of command line",
    )
    parser.add_argument(
        "--name",
        required=True,
        help="Semantic name for the diagram (used in folder name)",
    )
    parser.add_argument(
        "--why",
        "-w",
        default="Diagram generation via CLI",
        help="Provenance: why this diagram is being created",
    )
    parser.add_argument(
        "-n",
        "--candidates",
        type=int,
        default=3,
        help="Number of candidates to generate (default: 3)",
    )
    parser.add_argument(
        "--mode",
        "-m",
        choices=["svg", "direct"],
        default="direct",
        help="Generation mode: 'direct' (default) or 'svg' for SVG generation",
    )
    parser.add_argument(
        "--session",
        help="Session ID for provenance tracking",
    )

    args = parser.parse_args()

    # Get prompt
    if args.file:
        if not args.file.exists():
            print(f"Error: File not found: {args.file}", file=sys.stderr)
            sys.exit(1)
        prompt = args.file.read_text()
    elif args.prompt:
        prompt = args.prompt
    else:
        parser.error("Either prompt or --file is required")

    # Clean up prompt
    prompt = prompt.strip()
    if not prompt:
        print("Error: Empty prompt", file=sys.stderr)
        sys.exit(1)

    print("=" * 60)
    print("DIAGRAM GENERATION")
    print("=" * 60)
    print(f"Name: {args.name}")
    print(f"Mode: {args.mode}")
    print(f"Candidates: {args.candidates}")
    print("-" * 60)
    print("Prompt preview:")
    print(prompt[:500] + "..." if len(prompt) > 500 else prompt)
    print("=" * 60)

    try:
        from lib.diagram_gen import generate_diagram

        result = generate_diagram(
            prompt=prompt,
            semantic_name=args.name,
            provenance_why=args.why,
            n_candidates=args.candidates,
            conversation_id=args.session,
            mode=args.mode,
        )

        print("\n" + "=" * 60)
        print("RESULTS")
        print("=" * 60)
        print(f"ID: {result['id']}")
        print(f"Folder: {result['folder']}")
        print(f"Success: {result['success']}")

        if result["error"]:
            print(f"Error: {result['error']}")

        # Summary of candidates
        valid = sum(1 for c in result["candidates"] if c.get("success"))
        print(f"\nCandidates: {valid}/{len(result['candidates'])} successful")
        if result["selected_index"] is not None:
            print(f"Selected: candidate_{result['selected_index']}")

        if result["final_image"]:
            print(f"\nFinal image: {result['final_image']}")
        else:
            print("\nNo final image generated")

        print("=" * 60)

        if not result["success"]:
            sys.exit(1)

    except ImportError as e:
        print(f"Import error: {e}", file=sys.stderr)
        print("Try: uv add google-genai google-generativeai cairosvg pillow", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
