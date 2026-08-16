"""Pairwise comparison for health proposals and options.

This module provides systematic comparison between two alternatives (treatments,
supplements, approaches) using multiple LLMs for diverse perspectives.

Usage:
    from lib.pairwise_comparison import compare_options, compare_with_all_models

    # Compare two treatment options
    result = compare_options(
        option_a="Drug A monotherapy",
        option_b="Drug A + low-dose adjunct",
        context="For a patient with the profile in PROFILE.md",
        criteria=["efficacy", "safety", "cost", "convenience"]
    )

    # Get perspectives from all three models
    results = compare_with_all_models(
        option_a="...",
        option_b="...",
        context="..."
    )
"""

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent


class Winner(str, Enum):
    """Comparison result."""

    OPTION_A = "option_a"
    OPTION_B = "option_b"
    TIE = "tie"
    DEPENDS = "depends"  # Context-dependent, can't declare winner


@dataclass
class ComparisonResult:
    """Result of a pairwise comparison."""

    winner: Winner
    confidence: str  # "high", "medium", "low"
    reasoning: str
    option_a_strengths: list[str]
    option_a_weaknesses: list[str]
    option_b_strengths: list[str]
    option_b_weaknesses: list[str]
    criteria_breakdown: dict[str, str]  # criterion -> which option wins
    model: str
    provider: str


PROFILE_PATH = Path(__file__).parent.parent / "PROFILE.md"


def _load_patient_profile() -> str:
    """Load the user's profile so comparisons are personalised.

    Returns a placeholder (rather than raising) if the profile has not been filled in
    yet, so a fresh clone still runs.
    """
    if not PROFILE_PATH.exists():
        return "(No PROFILE.md yet -- create one so comparisons can be personalised.)"
    return PROFILE_PATH.read_text()


COMPARISON_PROMPT = """You are comparing two health/medical options for the user.

## User Profile

{patient_profile}

## Options to Compare

### Option A: {option_a}
{option_a_details}

### Option B: {option_b}
{option_b_details}

## Context
{context}

## Evaluation Criteria
{criteria_list}

## Your Task

Compare these options systematically. For each criterion, determine which option is better (or if they're equivalent).

Be specific and evidence-based:
- Cite evidence levels (A=meta-analysis, B=RCT, C=observational, M=mechanistic, D=case reports, E=anecdotal)
- Note interactions with the user's current medications/supplements
- Consider practical factors (cost, convenience, monitoring requirements)
- Flag any safety concerns specific to the user's profile

## Response Format (IMPORTANT - use this exact JSON structure)

```json
{{
    "winner": "option_a" | "option_b" | "tie" | "depends",
    "confidence": "high" | "medium" | "low",
    "reasoning": "2-3 sentence summary of why this option wins",
    "option_a_strengths": ["strength 1", "strength 2"],
    "option_a_weaknesses": ["weakness 1", "weakness 2"],
    "option_b_strengths": ["strength 1", "strength 2"],
    "option_b_weaknesses": ["weakness 1", "weakness 2"],
    "criteria_breakdown": {{
        "criterion1": "option_a wins because...",
        "criterion2": "option_b wins because...",
        "criterion3": "tie - both equivalent because..."
    }},
    "detailed_analysis": "Full analysis with evidence citations..."
}}
```

Provide your comparison:"""


def _format_criteria(criteria: list[str] | None) -> str:
    """Format criteria list for prompt."""
    if not criteria:
        criteria = [
            "efficacy",
            "safety",
            "evidence quality",
            "cost",
            "convenience",
            "interactions with current stack",
        ]
    return "\n".join(f"- **{c}**" for c in criteria)


def compare_options(
    option_a: str,
    option_b: str,
    context: str,
    option_a_details: str = "",
    option_b_details: str = "",
    criteria: list[str] | None = None,
    provider: str = "anthropic",
    model: str | None = None,
) -> ComparisonResult:
    """
    Compare two options using specified LLM.

    Args:
        option_a: Name/title of first option
        option_b: Name/title of second option
        context: Context for the comparison (what problem are we solving?)
        option_a_details: Additional details about option A
        option_b_details: Additional details about option B
        criteria: List of criteria to evaluate (default: efficacy, safety, cost, etc.)
        provider: "anthropic", "google", or "openai"
        model: Specific model (default: provider's best model)

    Returns:
        ComparisonResult with winner, reasoning, and breakdown
    """
    prompt = COMPARISON_PROMPT.format(
        patient_profile=_load_patient_profile(),
        option_a=option_a,
        option_b=option_b,
        option_a_details=option_a_details or "(no additional details)",
        option_b_details=option_b_details or "(no additional details)",
        context=context,
        criteria_list=_format_criteria(criteria),
    )

    # Get response from appropriate provider
    if provider == "anthropic":
        response_text, actual_model = _compare_with_anthropic(prompt, model)
    elif provider == "openai":
        response_text, actual_model = _compare_with_openai(prompt, model)
    else:
        response_text, actual_model = _compare_with_gemini(prompt, model)

    # Parse JSON response
    result = _parse_comparison_response(response_text, actual_model, provider)
    return result


def _compare_with_anthropic(prompt: str, model: str | None = None) -> tuple[str, str]:
    """Get comparison from Claude."""
    import anthropic

    if model is None:
        from lib.api_config import get_model_config

        model = get_model_config("primary").model

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=model,
        max_tokens=8192,
        system="You are a medical comparison expert. Return your analysis as valid JSON.",
        messages=[{"role": "user", "content": prompt}],
    )

    return response.content[0].text, response.model


def _compare_with_openai(prompt: str, model: str | None = None) -> tuple[str, str]:
    """Get comparison from GPT."""
    from openai import OpenAI

    if model is None:
        from lib.api_config import get_model_config

        model = get_model_config("critic_gpt").model

    client = OpenAI()
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "You are a medical comparison expert. Return your analysis as valid JSON.",
            },
            {"role": "user", "content": prompt},
        ],
        max_completion_tokens=16384,
    )

    return response.choices[0].message.content, response.model


def _compare_with_gemini(prompt: str, model: str | None = None) -> tuple[str, str]:
    """Get comparison from Gemini via proxy."""
    import os

    import requests

    if model is None:
        from lib.api_config import get_model_config

        model = get_model_config("critic").model

    proxy_url = os.getenv("GEMINI_PROXY_URL")
    proxy_key = os.getenv("GEMINI_PROXY_KEY", "")

    if not proxy_url:
        raise ValueError("GEMINI_PROXY_URL not configured")

    headers = {"Content-Type": "application/json"}
    if proxy_key:
        headers["X-Proxy-Key"] = proxy_key

    response = requests.post(
        f"{proxy_url}/v1/generate",
        headers=headers,
        json={
            "prompt": prompt,
            "model": model,
            "thinkingConfig": {"thinkingBudget": 16384},
        },
        timeout=180,
        verify=False,
    )

    if not response.ok:
        raise Exception(f"Gemini error: {response.status_code} - {response.text}")

    data = response.json()
    actual_model = data.get("raw", {}).get("modelVersion", model)
    return data.get("text", ""), actual_model


def _parse_comparison_response(response_text: str, model: str, provider: str) -> ComparisonResult:
    """Parse JSON response into ComparisonResult."""
    # Extract JSON from response (may be wrapped in markdown code blocks)
    json_str = response_text
    if "```json" in response_text:
        start = response_text.find("```json") + 7
        end = response_text.find("```", start)
        json_str = response_text[start:end].strip()
    elif "```" in response_text:
        start = response_text.find("```") + 3
        end = response_text.find("```", start)
        json_str = response_text[start:end].strip()

    try:
        data = json.loads(json_str)
    except json.JSONDecodeError:
        # Fallback: try to extract key fields manually
        data = {
            "winner": "depends",
            "confidence": "low",
            "reasoning": "Could not parse structured response",
            "option_a_strengths": [],
            "option_a_weaknesses": [],
            "option_b_strengths": [],
            "option_b_weaknesses": [],
            "criteria_breakdown": {},
            "detailed_analysis": response_text,
        }

    return ComparisonResult(
        winner=Winner(data.get("winner", "depends")),
        confidence=data.get("confidence", "low"),
        reasoning=data.get("reasoning", ""),
        option_a_strengths=data.get("option_a_strengths", []),
        option_a_weaknesses=data.get("option_a_weaknesses", []),
        option_b_strengths=data.get("option_b_strengths", []),
        option_b_weaknesses=data.get("option_b_weaknesses", []),
        criteria_breakdown=data.get("criteria_breakdown", {}),
        model=model,
        provider=provider,
    )


def compare_with_all_models(
    option_a: str,
    option_b: str,
    context: str,
    option_a_details: str = "",
    option_b_details: str = "",
    criteria: list[str] | None = None,
    providers: list[str] | None = None,
) -> dict[str, ComparisonResult]:
    """
    Get comparison from multiple models for diverse perspectives.

    Args:
        option_a: Name/title of first option
        option_b: Name/title of second option
        context: Context for the comparison
        option_a_details: Additional details about option A
        option_b_details: Additional details about option B
        criteria: List of criteria to evaluate
        providers: List of providers to use (default: all three)

    Returns:
        Dict mapping provider name to ComparisonResult
    """
    if providers is None:
        providers = ["anthropic", "google", "openai"]

    results = {}
    for provider in providers:
        try:
            result = compare_options(
                option_a=option_a,
                option_b=option_b,
                context=context,
                option_a_details=option_a_details,
                option_b_details=option_b_details,
                criteria=criteria,
                provider=provider,
            )
            results[provider] = result
        except Exception as e:
            print(f"Warning: {provider} comparison failed: {e}")

    return results


def summarize_consensus(results: dict[str, ComparisonResult]) -> str:
    """
    Summarize consensus across multiple model comparisons.

    Returns markdown summary of agreement/disagreement.
    """
    if not results:
        return "No comparison results available."

    winners = [r.winner for r in results.values()]

    # Check consensus
    unique_winners = set(winners)

    lines = ["## Pairwise Comparison Summary\n"]

    if len(unique_winners) == 1:
        winner = winners[0]
        lines.append(f"**Consensus**: All {len(results)} models agree on **{winner.value}**\n")
    else:
        lines.append("**No consensus**: Models disagree\n")
        for provider, result in results.items():
            lines.append(
                f"- **{provider}**: {result.winner.value} ({result.confidence} confidence)"
            )

    lines.append("\n### Model-by-Model Analysis\n")

    for provider, result in results.items():
        lines.append(f"#### {provider.title()} ({result.model})")
        lines.append(f"**Winner**: {result.winner.value} | **Confidence**: {result.confidence}")
        lines.append(f"\n{result.reasoning}\n")

        if result.criteria_breakdown:
            lines.append("**Criteria Breakdown**:")
            for criterion, analysis in result.criteria_breakdown.items():
                lines.append(f"- {criterion}: {analysis}")
            lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    # Test with a simple comparison
    import sys

    if len(sys.argv) >= 3:
        option_a = sys.argv[1]
        option_b = sys.argv[2]
        context = sys.argv[3] if len(sys.argv) > 3 else "General health optimization"

        print(f"Comparing: {option_a} vs {option_b}")
        print(f"Context: {context}\n")

        # Test with Claude only for quick test
        result = compare_options(
            option_a=option_a,
            option_b=option_b,
            context=context,
            provider="anthropic",
        )

        print(f"Winner: {result.winner.value}")
        print(f"Confidence: {result.confidence}")
        print(f"Reasoning: {result.reasoning}")
    else:
        print("Usage: python -m lib.pairwise_comparison <option_a> <option_b> [context]")
        print(
            "Example: python -m lib.pairwise_comparison 'Option A' 'Option B' 'Context for the comparison'"
        )
