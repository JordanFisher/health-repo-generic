#!/usr/bin/env python3
"""Gemini with Google Search grounding for web research.

Uses Gemini's grounding feature to search the web and synthesize results.
Useful for searching Reddit, forums, and other sources that are hard to access directly.

Usage:
    uv run python scripts/gemini_search.py "What do Reddit users say about <drug> side effects?"
    uv run python scripts/gemini_search.py --query "PCSK9 inhibitor patient experiences forums"
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load env vars
load_dotenv(Path(__file__).parent.parent / ".env")


def search_with_gemini(
    query: str,
    model: str | None = None,
    verbose: bool = False,
) -> dict:
    """
    Search the web using Gemini's grounding feature.

    Args:
        query: The search query / prompt
        model: Model to use (default: gemini-pro-latest)
        verbose: Print debug info

    Returns:
        Dict with text, sources, and search_queries
    """
    # Default to gemini-pro-latest (stable alias) if not specified
    if model is None:
        model = "gemini-pro-latest"

    if verbose:
        print(f"Using model: {model}")

    # Initialize client with explicit API key
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY or GOOGLE_API_KEY must be set in environment")

    client = genai.Client(api_key=api_key)

    # Configure grounding with Google Search
    grounding_tool = types.Tool(google_search=types.GoogleSearch())
    config = types.GenerateContentConfig(tools=[grounding_tool])

    if verbose:
        print(f"Sending query: {query[:100]}...")

    # Make the grounded request
    response = client.models.generate_content(
        model=model,
        contents=query,
        config=config,
    )

    # Extract response text
    text = response.text

    # Extract grounding metadata
    sources = []
    search_queries = []

    if response.candidates and len(response.candidates) > 0:
        candidate = response.candidates[0]
        if hasattr(candidate, "grounding_metadata") and candidate.grounding_metadata:
            metadata = candidate.grounding_metadata

            # Get grounding chunks (sources)
            if hasattr(metadata, "grounding_chunks") and metadata.grounding_chunks:
                for chunk in metadata.grounding_chunks:
                    if hasattr(chunk, "web") and chunk.web:
                        sources.append(
                            {
                                "uri": chunk.web.uri if hasattr(chunk.web, "uri") else None,
                                "title": chunk.web.title if hasattr(chunk.web, "title") else None,
                            }
                        )

            # Get search queries used
            if hasattr(metadata, "web_search_queries") and metadata.web_search_queries:
                search_queries = list(metadata.web_search_queries)

    return {
        "text": text,
        "sources": sources,
        "search_queries": search_queries,
        "model": model,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Search the web using Gemini with Google Search grounding"
    )
    parser.add_argument(
        "query",
        nargs="?",
        help="Search query / prompt",
    )
    parser.add_argument(
        "--query",
        "-q",
        dest="query_flag",
        help="Search query (alternative to positional)",
    )
    parser.add_argument(
        "--model",
        "-m",
        help="Model to use (default: gemini-pro-latest)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Print debug info",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )

    args = parser.parse_args()

    # Get query from either positional or flag
    query = args.query or args.query_flag
    if not query:
        parser.error("Query is required (positional or --query)")

    try:
        result = search_with_gemini(
            query=query,
            model=args.model,
            verbose=args.verbose,
        )

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print("\n" + "=" * 60)
            print("GEMINI GROUNDED SEARCH")
            print("=" * 60)
            print(f"\nModel: {result['model']}")

            if result["search_queries"]:
                print("\nSearch queries used:")
                for q in result["search_queries"]:
                    print(f"  - {q}")

            print(f"\n{'-' * 60}")
            print(result["text"])
            print(f"{'-' * 60}")

            if result["sources"]:
                print(f"\nSources ({len(result['sources'])}):")
                for src in result["sources"]:
                    title = src.get("title", "Untitled")
                    uri = src.get("uri", "No URL")
                    print(f"  - {title}")
                    print(f"    {uri}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
