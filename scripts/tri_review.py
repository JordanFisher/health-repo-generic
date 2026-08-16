#!/usr/bin/env python3
"""Tri-Review System for Health-Repo.

Coordinates reviews from Claude, GPT, and Gemini in parallel, then has Claude
aggregate the results with critical analysis ("Critique of Critiques").

Usage:
    # Standard health review
    uv run python scripts/tri_review.py proposals/2512-xxx/proposal.md
    uv run python scripts/tri_review.py proposal.md --context "V4.0 post-genetics update"

    # Custom prompt (for research, deep dives, etc.)
    uv run python scripts/tri_review.py document.md --custom-prompt "Evaluate all drug interactions"
    uv run python scripts/tri_review.py document.md --custom-prompt-file prompts/my_prompt.md

    # Synthesis mode (for brainstorming - combines ideas instead of critiquing)
    uv run python scripts/tri_review.py document.md --mode synthesis

    # Dry run (print results, don't save)
    uv run python scripts/tri_review.py proposal.md --dry-run

    # Skip aggregation (just run the 3 reviews)
    uv run python scripts/tri_review.py proposal.md --no-aggregate
"""

import argparse
import concurrent.futures
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.api_config import ModelConfig, get_api_key, get_model_config
from lib.review_prompts import get_aggregation_prompt, get_health_prompt

REPO_ROOT = Path(__file__).parent.parent


# ============================================================================
# API CALL FUNCTIONS
# ============================================================================


def call_claude(prompt: str, config: ModelConfig) -> str:
    """Call Claude API with extended thinking. Uses streaming to avoid timeouts."""
    import anthropic

    api_key = get_api_key("anthropic")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY not set")
    client = anthropic.Anthropic(api_key=api_key)

    max_tokens = config.max_tokens or 16000

    kwargs = {
        "model": config.model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }

    if config.thinking_budget:
        kwargs["max_tokens"] = max(max_tokens, config.thinking_budget + 4000)
        # Opus 4.6+/4.7/4.8, Sonnet 4.6, Fable 5 use ADAPTIVE thinking + output_config.effort;
        # the old enabled+budget_tokens form 400s on Opus 4.7/4.8. (Per claude-api skill.)
        if any(
            m in config.model
            for m in (
                "opus-4-6",
                "opus-4-7",
                "opus-4-8",
                "sonnet-4-6",
                "fable-5",
                "mythos-5",
                # Claude 5 family -- adaptive-only too. NB "opus-5" does not
                # substring-match the older "claude-opus-4-5-*" ids.
                "opus-5",
                "sonnet-5",
                "haiku-5",
            )
        ):
            kwargs["thinking"] = {"type": "adaptive"}
        else:
            kwargs["thinking"] = {"type": "enabled", "budget_tokens": config.thinking_budget}

    # Reasoning depth. The pinned SDK (anthropic 0.75.0) has no typed `output_config`
    # kwarg, so it must go through extra_body. Effort defaults to "high" server-side when
    # omitted; api_config.yaml sets xhigh for the review roles.
    if config.effort:
        kwargs["extra_body"] = {"output_config": {"effort": config.effort}}

    # Use streaming to avoid timeout on long requests. Fable 5's safety classifiers can
    # decline biology/medicine prompts (stop_reason == "refusal") -- most of this repo is
    # exactly that -- so fall back to the bio-safe engine configured in api_config.yaml.
    from lib.anthropic_fallback import stream_with_refusal_fallback

    model = kwargs.pop("model")
    result = stream_with_refusal_fallback(
        client, model=model, fallback_model=config.fallback_model, **kwargs
    )
    return result.text


def call_gpt(prompt: str, config: ModelConfig) -> str:
    """Call GPT API using the responses endpoint."""
    from openai import OpenAI

    api_key = get_api_key("openai")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not set")
    client = OpenAI(api_key=api_key)

    kwargs = {
        "model": config.model,
        "input": prompt,
    }

    if config.reasoning_effort:
        kwargs["reasoning"] = {"effort": config.reasoning_effort}

    response = client.responses.create(**kwargs)

    if hasattr(response, "output_text") and response.output_text:
        return response.output_text

    # Fallback extraction
    if hasattr(response, "output") and response.output:
        for item in response.output:
            if hasattr(item, "content") and item.content:
                for content in item.content:
                    if hasattr(content, "text"):
                        return content.text
    return str(response)


def call_gemini(prompt: str, config: ModelConfig) -> str:
    """Call Gemini API. Tries google-genai directly, falls back to proxy."""
    try:
        return _call_gemini_direct(prompt, config)
    except Exception as direct_err:
        # Fall back to proxy if direct fails
        proxy_url = os.getenv("GEMINI_PROXY_URL", "")
        if proxy_url:
            print(f"  (Direct Gemini failed: {direct_err}, trying proxy...)", flush=True)
            return _call_gemini_proxy(prompt, config, proxy_url)
        raise


def _call_gemini_direct(prompt: str, config: ModelConfig) -> str:
    """Call Gemini using google-genai library directly."""
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types

    load_dotenv(REPO_ROOT / ".env")

    api_key = get_api_key("google")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not set")

    client = genai.Client(api_key=api_key)

    gen_config = types.GenerateContentConfig(
        temperature=1.0,  # Gemini recommends 1.0 for reasoning (lower causes looping)
        max_output_tokens=config.max_tokens or 16000,
    )

    if config.thinking_level and config.thinking_level.upper() != "NONE":
        gen_config.thinking_config = types.ThinkingConfig(
            thinking_level=config.thinking_level.upper(),
        )

    response = client.models.generate_content(
        model=config.model,
        contents=prompt,
        config=gen_config,
    )

    if response.candidates and len(response.candidates) > 0:
        candidate = response.candidates[0]
        if candidate.content and candidate.content.parts:
            text_parts = [p.text for p in candidate.content.parts if hasattr(p, "text") and p.text]
            return "\n".join(text_parts)
    return ""


def _call_gemini_proxy(prompt: str, config: ModelConfig, proxy_url: str) -> str:
    """Call Gemini via Cloudflare proxy (fallback)."""
    import requests

    proxy_key = os.getenv("GEMINI_PROXY_KEY", "")
    headers = {"Content-Type": "application/json"}
    if proxy_key:
        headers["X-Proxy-Key"] = proxy_key

    max_retries = 3
    backoff_times = [5, 15, 30]

    for attempt in range(max_retries + 1):
        try:
            response = requests.post(
                f"{proxy_url}/v1/generate",
                headers=headers,
                json={
                    "prompt": prompt,
                    "model": config.model,
                    "generationConfig": {"thinking_level": "high"},
                },
                timeout=180,
                verify=False,
            )
            if response.ok:
                data = response.json()
                return data.get("text", "")
            if response.status_code >= 500 and attempt < max_retries:
                wait = backoff_times[attempt]
                print(f"  Gemini proxy {response.status_code}, retry in {wait}s...", flush=True)
                time.sleep(wait)
                continue
            raise Exception(f"Gemini proxy error: {response.status_code} - {response.text}")
        except Exception as e:
            if "proxy error" not in str(e) and attempt < max_retries:
                wait = backoff_times[attempt]
                print(f"  Gemini request failed: {e}, retry in {wait}s...", flush=True)
                time.sleep(wait)
                continue
            raise


def call_model(provider: str, prompt: str, config: ModelConfig) -> str:
    """Call a model based on provider."""
    if provider == "anthropic":
        return call_claude(prompt, config)
    elif provider == "openai":
        return call_gpt(prompt, config)
    elif provider == "google":
        return call_gemini(prompt, config)
    else:
        raise ValueError(f"Unknown provider: {provider}")


# ============================================================================
# MAIN TRI-REVIEW LOGIC
# ============================================================================


def run_tri_review(
    file_path: str | Path,
    context: str | None = None,
    output_dir: str | Path | None = None,
    dry_run: bool = False,
    custom_prompt: str | None = None,
    custom_prompt_file: str | Path | None = None,
    mode: str = "critique",
    no_aggregate: bool = False,
    hint: str = "tri_review",
) -> dict:
    """Run the full tri-review process.

    Args:
        file_path: Path to document to review
        context: Optional context about the document
        output_dir: Directory to save reviews (default: reviews/ in doc parent)
        dry_run: If True, print results without saving
        custom_prompt: Custom prompt string (overrides health prompt)
        custom_prompt_file: Path to file containing custom prompt
        mode: "critique" (default) or "synthesis" for brainstorming
        no_aggregate: Skip the aggregation step
        hint: Semantic hint for filenames

    Returns:
        Dict with reviews, aggregation, and timestamp
    """
    file_path = Path(file_path)

    # Load custom prompt from file if specified
    if custom_prompt_file:
        custom_prompt_file = Path(custom_prompt_file)
        if not custom_prompt_file.exists():
            raise ValueError(f"Custom prompt file not found: {custom_prompt_file}")
        custom_prompt = custom_prompt_file.read_text()

    # Load document
    content = file_path.read_text()

    if context is None:
        context = f"Health document: {file_path.name}"

    # Determine output directory
    if output_dir is None:
        output_dir = file_path.parent / "reviews"
    else:
        output_dir = Path(output_dir)

    if not dry_run:
        output_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    # Get model configs
    claude_config = get_model_config("critic_claude")
    gpt_config = get_model_config("critic_gpt")
    gemini_config = get_model_config("critic")

    # Build review prompt
    if custom_prompt:
        review_prompt = f"""{custom_prompt}

---
## Document

{content}

---
## Context

{context}
"""
    else:
        review_prompt = get_health_prompt(document=content, context=context)

    # Run reviews in parallel
    print("\n" + "=" * 60, flush=True)
    print("TRI-REVIEW: Running Claude, GPT, and Gemini in parallel...", flush=True)
    print("=" * 60, flush=True)
    print(f"  Document: {file_path}", flush=True)
    print(f"  Context: {context}", flush=True)
    print(f"  Mode: {mode}", flush=True)
    print(f"  Starting CLAUDE ({claude_config.model})...", flush=True)
    print(f"  Starting GPT ({gpt_config.model})...", flush=True)
    print(f"  Starting GEMINI ({gemini_config.model})...", flush=True)
    print(flush=True)

    reviews = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(
                call_model, claude_config.provider.value, review_prompt, claude_config
            ): "claude",
            executor.submit(
                call_model, gpt_config.provider.value, review_prompt, gpt_config
            ): "gpt",
            executor.submit(
                call_model, gemini_config.provider.value, review_prompt, gemini_config
            ): "gemini",
        }

        for future in concurrent.futures.as_completed(futures):
            model_name = futures[future]
            try:
                reviews[model_name] = future.result()
                chars = len(reviews[model_name])
                print(f"  -> {model_name.upper()} complete ({chars:,} chars)", flush=True)
            except Exception as e:
                print(f"  !! {model_name.upper()} FAILED: {e}", file=sys.stderr, flush=True)
                reviews[model_name] = f"[REVIEW FAILED: {e}]"

    # Aggregation step
    aggregation = None
    if not no_aggregate and len([v for v in reviews.values() if not v.startswith("[REVIEW")]) >= 2:
        aggregation_prompt = get_aggregation_prompt(
            document=content,
            claude_review=reviews.get("claude", "[No Claude review]"),
            gpt_review=reviews.get("gpt", "[No GPT review]"),
            gemini_review=reviews.get("gemini", "[No Gemini review]"),
            context=context,
            mode=mode,
        )

        aggregator_config = get_model_config("aggregator")
        print(
            f"\n--- Aggregating with Claude ({aggregator_config.model})...",
            flush=True,
        )
        try:
            aggregation = call_model(
                aggregator_config.provider.value, aggregation_prompt, aggregator_config
            )
            print(f"-> Aggregation complete ({len(aggregation):,} chars)", flush=True)
        except Exception as e:
            print(f"!! Aggregation FAILED: {e}", file=sys.stderr, flush=True)
            aggregation = f"[AGGREGATION FAILED: {e}]"

    # Save results
    if not dry_run:
        # Save individual reviews as YAML
        reviews_file = output_dir / f"tri-reviews-{timestamp}.yaml"
        reviews_data = {
            "timestamp": timestamp,
            "source_file": str(file_path),
            "context": context,
            "mode": mode,
            "models": {
                "claude": claude_config.model,
                "gpt": gpt_config.model,
                "gemini": gemini_config.model,
            },
            "reviews": reviews,
        }
        with open(reviews_file, "w") as f:
            yaml.dump(reviews_data, f, default_flow_style=False, allow_unicode=True)
        print(f"\nIndividual reviews saved to: {reviews_file}")

        # Save aggregation as markdown
        if aggregation:
            agg_file = output_dir / f"tri-aggregation-{timestamp}.md"
            mode_label = "Synthesis" if mode == "synthesis" else "Aggregation"
            with open(agg_file, "w") as f:
                f.write(f"# Tri-Review {mode_label}\n\n")
                f.write(f"**Source:** {file_path}\n")
                f.write(f"**Date:** {datetime.now().isoformat()}\n")
                f.write(f"**Mode:** {mode}\n")
                if context:
                    f.write(f"**Context:** {context}\n")
                f.write(f"**Models:** Claude={claude_config.model}, ")
                f.write(f"GPT={gpt_config.model}, Gemini={gemini_config.model}\n")
                f.write("\n---\n\n")
                f.write(aggregation)
            print(f"Aggregation saved to: {agg_file}")

    # Print results
    print("\n" + "=" * 60)
    print("TRI-REVIEW COMPLETE")
    print("=" * 60)

    if aggregation:
        print(f"\n{aggregation}")
    else:
        # Print individual reviews if no aggregation
        for model_name, review_text in reviews.items():
            print(f"\n{'=' * 40}")
            print(f"  {model_name.upper()} REVIEW")
            print(f"{'=' * 40}")
            print(review_text[:2000])
            if len(review_text) > 2000:
                print(f"\n... ({len(review_text) - 2000} more chars, see saved file)")

    return {
        "reviews": reviews,
        "aggregation": aggregation,
        "timestamp": timestamp,
    }


def main():
    parser = argparse.ArgumentParser(description="Run tri-review on a health document")
    parser.add_argument("file", help="Path to document to review")
    parser.add_argument("--context", "-c", help="Context about the document (defaults to filename)")
    parser.add_argument("--output", "-o", help="Output directory for reviews")
    parser.add_argument(
        "--dry-run", "-n", action="store_true", help="Output results without saving files"
    )
    parser.add_argument(
        "--custom-prompt", "-p", help="Custom prompt string (overrides health prompt)"
    )
    parser.add_argument("--custom-prompt-file", "-f", help="Path to file containing custom prompt")
    parser.add_argument(
        "--mode",
        "-m",
        choices=["critique", "synthesis"],
        default="critique",
        help="Aggregation mode: 'critique' for reviews, 'synthesis' for brainstorming",
    )
    parser.add_argument(
        "--no-aggregate",
        action="store_true",
        help="Skip the aggregation step (just run 3 individual reviews)",
    )
    parser.add_argument(
        "--hint",
        default="tri_review",
        help="Semantic hint for filenames (e.g., 'round_1', 'post_edit')",
    )

    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: File not found: {args.file}", file=sys.stderr)
        sys.exit(1)

    run_tri_review(
        args.file,
        context=args.context,
        output_dir=args.output,
        dry_run=args.dry_run,
        custom_prompt=args.custom_prompt,
        custom_prompt_file=args.custom_prompt_file,
        mode=args.mode,
        no_aggregate=args.no_aggregate,
        hint=args.hint,
    )


if __name__ == "__main__":
    main()
