"""Second opinion / critique using external LLM (Gemini).

This module provides adversarial review of brainstorms and proposals
using a different LLM to get outside perspective.

Usage:
    from lib.second_opinion import get_second_opinion, critique_with_tracking

    # Simple critique
    critique = get_second_opinion(
        document="...",
        context="This is a brainstorm on lipid lowering..."
    )

    # With full tracking (recommended)
    critique_text, saved_path = critique_with_tracking(
        file_path="proposals/lipid-lowering/proposal.md",
        context="Proposal for a lipid lowering approach",
        semantic_hint="initial-review",
    )
"""

import os
import time
from pathlib import Path

import requests
import yaml
from dotenv import load_dotenv

from lib.entities.base import Provenance
from lib.entities.document_metadata import (
    DocumentMetadata,
    ReviewVerdict,
)

# Load environment variables
REPO_ROOT = Path(__file__).parent.parent
load_dotenv(REPO_ROOT / ".env")

# Gemini Proxy URL - use Cloudflare Worker proxy to bypass network restrictions
GEMINI_PROXY_URL = os.getenv("GEMINI_PROXY_URL", "https://gemini-proxy.example-user.workers.dev")
GEMINI_PROXY_KEY = os.getenv("GEMINI_PROXY_KEY", "")

# Path to the user's full health profile
PROFILE_PATH = REPO_ROOT / "PROFILE.md"


def _load_patient_profile() -> str:
    """Load the user's full health profile from PROFILE.md.

    Raises:
        FileNotFoundError: If PROFILE.md doesn't exist.
    """
    if not PROFILE_PATH.exists():
        raise FileNotFoundError(
            f"Patient profile not found at {PROFILE_PATH}. "
            "Create PROFILE.md with the full health profile for personalized reviews."
        )
    return PROFILE_PATH.read_text()


def _get_critic_model() -> str:
    """Load critic model from api_config using the official config module."""
    from lib.api_config import get_model_config

    return get_model_config("critic").model


CRITIQUE_PROMPT_TEMPLATE = """You are an expert health and medical reviewer with deep expertise in cardiovascular medicine, clinical pharmacology, and evidence-based medicine.

Your job is to provide **balanced, evidence-based critique** of health recommendations. You must:
1. **Acknowledge what's well-reasoned** - Note where the document makes sound, profile-specific decisions
2. **Identify genuine issues** - Point out real problems with evidence and reasoning
3. **Distinguish generic vs profile-specific logic** - Generic guidelines may not apply to unusual profiles like the user's (see their profile)

Do NOT dismiss ideas out of hand or with vague concerns. Do NOT apply generic cardiology guidelines without considering whether they fit this specific profile.

## Patient Profile Context

{patient_profile}

## How to Handle Axioms

If the document contains an "Axioms" section, you MUST treat those axioms as TRUE for the purpose of your review. Do not critique or question the axioms themselves. Instead, focus your critique on:
- Whether the proposal achieves its stated goals GIVEN the axioms
- Whether the logic connecting evidence to conclusions is sound
- Whether there are practical challenges even if the axioms hold

**However:** If you have significant concerns about whether the axioms themselves are achievable/realistic, you may note those concerns separately in an "Axiom Concerns" section.

## How to Handle Constraints

If the document contains a "Constraints" section (e.g., must be compatible with current medications), evaluate whether the proposal actually meets those constraints.

## Critique Focus Areas

1. **Evidence quality** - Is the cited evidence actually strong? Are there better studies? Is this Level A/B/C evidence?
2. **Drug/supplement interactions** - Are there interactions with the user's current stack that were missed?
3. **Personalization gaps** - Does this actually apply to the user's specific profile (see their profile)?
4. **Safety concerns** - Are side effects adequately addressed? Any contraindications missed?
5. **Alternative approaches** - Are there better-evidenced alternatives? Only if clearly superior.
6. **Missing specificity** - Are dosing, timing, and monitoring adequately specified?
7. **Mechanistic gaps** - Is the mechanism of action well-understood? Any concerns about proposed pathways?

## Suggest What's Missing (IMPORTANT)

Beyond validating what's IN the proposal, actively consider what might be MISSING:

1. **Interventions not mentioned** - Are there evidence-based supplements, medications, or lifestyle interventions that would benefit the user's specific profile but aren't included? Consider their specific combination of conditions and genetic variants.

2. **Diagnostic gaps** - Are there tests or imaging that should be done but aren't mentioned?

3. **Monitoring gaps** - Are there biomarkers or symptoms that should be tracked but aren't specified?

4. **Lifestyle factors** - Are there dietary changes, exercise modifications, or behavioral interventions that would complement the protocol?

5. **Emerging therapies** - Are there promising newer interventions (approved or in late-stage trials) relevant to the user's conditions?

For each suggestion, provide:
- What you're suggesting
- Why it would benefit the user specifically
- Evidence level (A/B/C/M/D/E)
- Any contraindications or interactions with the current protocol

## Follow-up Questions for the Patient (IMPORTANT)

Based on your review, identify information gaps that could be resolved by asking the user directly. Consider:

1. **Symptom clarification** - Are there symptoms mentioned that need more detail? (frequency, severity, triggers, timing, what makes it better/worse)

2. **Family history gaps** - Is there family health information that would change your recommendations if known?

3. **Treatment response** - Are there prior treatments mentioned where the response/outcome isn't clear?

4. **Lifestyle details** - Are there habits, diet patterns, or environmental factors that could affect the recommendations?

5. **Medication/supplement history** - Are there details about past or current substances that would help? (doses, duration, why stopped, side effects experienced)

For each question:
- State the specific question to ask the user
- Explain why the answer matters for the protocol
- Note what you would recommend differently based on possible answers

**Example format:**
> **Q: When you had palpitations from B vitamins in Sept 2025, which specific products were you taking and at what doses?**
> *Why it matters:* Could distinguish methylfolate sensitivity vs B12 form vs dose-related. If methylfolate-specific, may need hydroxycobalamin-only approach.

## Review Standards

- Every criticism must include: (a) the specific problem, (b) why it matters, (c) a suggested fix or path forward
- "More research needed" is not valid criticism. "The cited study (X) had only N=50 and no control group" is valid.
- Rate evidence levels: A (meta-analysis), B (RCT), C (observational), M (mechanistic), D (case reports), E (anecdotal)
- Note any conflicts with established clinical guidelines (ACC/AHA, etc.)

Context: {context}

Document to critique:
---
{document}
---

Provide your critique in markdown format with clear sections for each type of concern.

## Verdict Instructions (IMPORTANT)

Your review MUST end with EXACTLY this format on its own line:

**Overall Assessment: [VERDICT]**

Where VERDICT is one of these exact strings (case-insensitive):
- VIABLE
- READY FOR PHASE 0
- AXIOM CONDITIONAL
- NEEDS WORK
- FUNDAMENTALLY FLAWED

### Verdict Definitions

- **VIABLE** - No blocking issues. Ready to implement or already validated.
- **READY FOR PHASE 0** - Logic is sound. Proceed to experimental validation. Use this when: the analysis is complete, concerns have been addressed, but physical experiments are needed to validate assumptions. This is NOT "needs work" - it means the proposal is ready for the next stage.
- **AXIOM CONDITIONAL** - Would be viable IF stated axioms hold. Use this when: the proposal logic is sound given its axioms, but you have concerns about whether the axioms themselves are achievable. Note your axiom concerns in a separate section.
- **NEEDS WORK** - Has fixable issues that should be addressed before proceeding. Use this for: calculation errors, missing analysis, incomplete reasoning, or concerns that CAN be resolved with more work on paper.
- **FUNDAMENTALLY FLAWED** - Core approach won't work. Use sparingly - only when there's a physics/engineering impossibility that no amount of iteration can fix.

**Key distinction:** If concerns can be resolved with Phase 0 experiments, that's READY FOR PHASE 0, not NEEDS WORK. Reserve NEEDS WORK for paper issues, not experimental validation needs.

**CRITICAL:** The final line of your review must be exactly: **Overall Assessment: [VERDICT]**
"""


def get_second_opinion(
    document: str,
    context: str = "Health proposal for cardiovascular optimization",
    model: str | None = None,
    provider: str | None = None,
    return_prompt: bool = False,
    return_full_response: bool = False,
    reasoning_effort: str = "high",  # "low", "medium", "high", "xhigh" for GPT
) -> str | tuple[str, str] | dict:
    """
    Get adversarial critique of a document using external LLM.

    Args:
        document: The document content to critique
        context: Brief context about what this document is
        model: Model to use (default: from api_config.yaml critic model)
        provider: Provider to use ("anthropic", "google", "openai"). Default: from config.
        return_prompt: If True, return (critique, prompt) tuple instead of just critique
        return_full_response: If True, return dict with text, prompt, model_version, usage
        reasoning_effort: For GPT only - "low", "medium", "high" (default), or "xhigh" (30+ min)

    Returns:
        Critique text, or (critique, prompt) tuple if return_prompt=True,
        or full response dict if return_full_response=True

    Raises:
        ValueError: If required config not found
        Exception: If API call fails
    """
    from lib.api_config import get_critic_config

    # Determine provider and model using config
    if provider is None and model is None:
        # Use default critic config (Gemini)
        critic_config = get_critic_config()
        provider = critic_config.provider.value
        model = critic_config.model
    elif provider is None:
        # Model specified but not provider - infer from model name
        if "claude" in model.lower():
            provider = "anthropic"
        elif "gemini" in model.lower():
            provider = "google"
        elif "gpt" in model.lower():
            provider = "openai"
        else:
            provider = "google"  # Default to Gemini
    elif model is None:
        # Provider specified but not model - use provider's config
        critic_config = get_critic_config(provider)
        model = critic_config.model

    # Format the prompt with full patient profile
    patient_profile = _load_patient_profile()
    prompt = CRITIQUE_PROMPT_TEMPLATE.format(
        patient_profile=patient_profile,
        context=context,
        document=document,
    )

    # Route to appropriate provider
    if provider == "anthropic":
        # Refusal fallback applies regardless of how `model` was chosen (Fable can decline
        # biology prompts; see lib/anthropic_fallback.py).
        fallback_model = get_critic_config("anthropic").fallback_model
        return _critique_with_anthropic(
            model, prompt, return_prompt, return_full_response, fallback_model
        )
    elif provider == "openai":
        return _critique_with_openai(
            model, prompt, return_prompt, return_full_response, reasoning_effort
        )
    else:
        return _critique_with_gemini(model, prompt, return_prompt, return_full_response)


def _critique_with_anthropic(
    model: str,
    prompt: str,
    return_prompt: bool = False,
    return_full_response: bool = False,
    fallback_model: str | None = None,
) -> str | tuple[str, str] | dict:
    """Get critique using Anthropic's Claude with extended thinking."""
    import anthropic

    from lib.api_config import get_critic_config

    client = anthropic.Anthropic()

    # Use extended thinking for deep analysis (Opus 4.5 supports up to 128K thinking tokens)
    # max_tokens must be > budget_tokens; budget goes toward thinking, remainder toward response
    # Using streaming for long operations (required for >10 min operations)
    critique_text = ""
    thinking_text = ""

    # Opus 4.6+/4.7/4.8, Sonnet 4.6, Fable 5 use ADAPTIVE thinking + output_config.effort.
    # The old enabled+budget_tokens form 400s on Opus 4.7/4.8 ("thinking.type.enabled not
    # supported"). max_tokens still applies; budget_tokens is removed. (Per claude-api skill.)
    _adaptive = any(
        m in model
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
    )
    _thinking_kwargs = (
        {"thinking": {"type": "adaptive"}}
        if _adaptive
        else {"thinking": {"type": "enabled", "budget_tokens": 32000}}
    )
    # Reasoning depth. Second opinions are "important work" -> xhigh per api_config.yaml.
    # The pinned SDK (anthropic 0.75.0) has no typed `output_config` kwarg, so send it via
    # extra_body. Effort defaults to "high" server-side when omitted.
    _effort = get_critic_config("anthropic").effort
    if _effort:
        _thinking_kwargs["extra_body"] = {"output_config": {"effort": _effort}}
    # Fable 5 can decline biology/medicine prompts outright (stop_reason == "refusal").
    # Retry on the bio-safe engine rather than returning an empty critique.
    from lib.anthropic_fallback import stream_with_refusal_fallback

    result = stream_with_refusal_fallback(
        client,
        model=model,
        fallback_model=fallback_model,
        max_tokens=64000,
        **_thinking_kwargs,
        messages=[{"role": "user", "content": prompt}],
    )
    response = result.response

    # Extended thinking responses have multiple content blocks
    # Find the text block (not the thinking block)
    for block in response.content:
        if block.type == "text":
            critique_text = block.text
        elif block.type == "thinking":
            thinking_text = block.thinking

    thinking_tokens = len(thinking_text) // 4 if thinking_text else 0  # Rough estimate

    usage = {
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
        "totalTokenCount": response.usage.input_tokens + response.usage.output_tokens,
        "thoughtsTokenCount": thinking_tokens,
    }

    if return_full_response:
        return {
            "text": critique_text,
            "prompt": prompt,
            "requested_model": model,
            "actual_model": response.model,
            "usage": usage,
        }

    if return_prompt:
        return critique_text, prompt
    return critique_text


def _critique_with_openai(
    model: str,
    prompt: str,
    return_prompt: bool = False,
    return_full_response: bool = False,
    reasoning_effort: str = "high",
) -> str | tuple[str, str] | dict:
    """Get critique using OpenAI's GPT-5.2 Pro via Responses API.

    Uses GPT-5.2 Pro with configurable reasoning effort.
    - "low": Fast, basic reasoning
    - "medium": Balanced speed/depth
    - "high": Deep analysis (default, ~2-5 minutes)
    - "xhigh": Maximum depth (30+ minutes for complex requests)
    """
    from openai import OpenAI

    client = OpenAI()

    # Override to use GPT-5.2 Pro for maximum reasoning capability
    # GPT-5.2 Pro is only available via Responses API
    from lib.api_config import Provider, get_critic_config

    actual_model = get_critic_config(Provider.OPENAI).model

    # Full prompt with system context embedded (Responses API uses input, not messages)
    full_prompt = (
        "You are a skeptical health and medical reviewer. "
        "Provide thorough, evidence-based critique.\n\n" + prompt
    )

    # Use Responses API with configurable reasoning effort
    response = client.responses.create(
        model=actual_model,
        input=[{"role": "user", "content": full_prompt}],
        reasoning={"effort": reasoning_effort},
    )

    # Extract text from response
    critique_text = response.output_text

    # Get usage info (structure differs from chat completions)
    usage = {
        "input_tokens": response.usage.input_tokens
        if hasattr(response.usage, "input_tokens")
        else 0,
        "output_tokens": response.usage.output_tokens
        if hasattr(response.usage, "output_tokens")
        else 0,
        "totalTokenCount": response.usage.total_tokens
        if hasattr(response.usage, "total_tokens")
        else 0,
        "reasoning_tokens": response.usage.reasoning_tokens
        if hasattr(response.usage, "reasoning_tokens")
        else 0,
    }

    if return_full_response:
        return {
            "text": critique_text,
            "prompt": prompt,
            "requested_model": model,
            "actual_model": response.model,
            "usage": usage,
        }

    if return_prompt:
        return critique_text, prompt
    return critique_text


def _critique_with_gemini(
    model: str,
    prompt: str,
    return_prompt: bool = False,
    return_full_response: bool = False,
) -> str | tuple[str, str] | dict:
    """Get critique using Google's Gemini via proxy."""
    if not GEMINI_PROXY_URL:
        raise ValueError(
            "GEMINI_PROXY_URL not found in environment. Set it to your Cloudflare Worker URL."
        )

    # Build headers
    headers = {"Content-Type": "application/json"}
    if GEMINI_PROXY_KEY:
        headers["X-Proxy-Key"] = GEMINI_PROXY_KEY

    # Call Gemini via proxy with retry logic
    max_retries = 3
    backoff_times = [5, 15, 30]  # seconds
    last_error = None
    response = None

    for attempt in range(max_retries + 1):
        try:
            response = requests.post(
                f"{GEMINI_PROXY_URL}/v1/generate",
                headers=headers,
                json={
                    "prompt": prompt,
                    "model": model,
                    # Gemini 3 uses thinking_level (not thinkingBudget which is 2.5)
                    # "high" maximizes reasoning depth
                    "generationConfig": {
                        "thinking_level": "high",
                    },
                },
                timeout=180,  # Increased timeout for extended thinking
                verify=False,  # Skip SSL verification for proxy environments
            )

            if response.ok:
                break  # Success, exit retry loop

            # Check if error is retryable (5xx server errors)
            if response.status_code >= 500 and attempt < max_retries:
                wait_time = backoff_times[attempt]
                print(
                    f"Gemini API error {response.status_code}, "
                    f"retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})..."
                )
                time.sleep(wait_time)
                last_error = f"Gemini proxy error: {response.status_code} - {response.text}"
                continue

            # Non-retryable error or exhausted retries
            raise Exception(f"Gemini proxy error: {response.status_code} - {response.text}")

        except requests.exceptions.RequestException as e:
            # Network errors, timeouts, etc. - retry these
            if attempt < max_retries:
                wait_time = backoff_times[attempt]
                print(
                    f"Request failed: {e}, "
                    f"retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})..."
                )
                time.sleep(wait_time)
                last_error = str(e)
                continue
            raise Exception(f"Gemini request failed after {max_retries} retries: {e}") from e

    # If we get here without response.ok, raise the last error
    if response is None or not response.ok:
        raise Exception(
            last_error
            or f"Gemini proxy error: {response.status_code if response else 'no response'}"
        )

    data = response.json()

    if "error" in data:
        raise Exception(f"Gemini API error: {data['error']}")

    critique_text = data.get("text", "")

    # Extract actual model version from Gemini's response
    model_version = data.get("raw", {}).get("modelVersion", model)
    usage = data.get("usage", {})

    if return_full_response:
        return {
            "text": critique_text,
            "prompt": prompt,
            "requested_model": model,
            "actual_model": model_version,
            "usage": usage,
        }

    if return_prompt:
        return critique_text, prompt
    return critique_text


def critique_file(file_path: str | Path, context: str | None = None) -> str:
    """
    Critique a file by path.

    Args:
        file_path: Path to the file to critique
        context: Optional context (defaults to filename)

    Returns:
        Critique text
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    document = path.read_text()

    if context is None:
        context = f"Document: {path.name}"

    return get_second_opinion(document, context)


def save_critique(
    file_path: str | Path,
    critique: str,
    output_dir: str | Path | None = None,
) -> Path:
    """
    Save critique to a file alongside the original.

    Args:
        file_path: Path to the original file
        critique: The critique text
        output_dir: Directory to save critique (default: same as original)

    Returns:
        Path to the saved critique file
    """
    path = Path(file_path)

    if output_dir is None:
        output_dir = path.parent
    else:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

    # Create critique filename
    critique_name = f"{path.stem}-critique.md"
    critique_path = output_dir / critique_name

    # Write critique with header
    header = f"""---
purpose: Gemini critique of {path.name}
source_file: {path}
status: needs_review
---

# Second Opinion Critique: {path.stem}

"""
    critique_path.write_text(header + critique)

    return critique_path


def parse_verdict(critique_text: str) -> ReviewVerdict | None:
    """
    Extract the verdict from critique text.

    Looks for: "Overall Assessment: [VERDICT]" or "Verdict: [VERDICT]"
    Skips YAML frontmatter and auto-generated headers to find the actual reviewer verdict.
    """
    # Order matters - check more specific phrases first to avoid false matches
    # e.g., "ready for phase 0" should match before "viable"
    verdict_map = [
        ("ready for phase 0", ReviewVerdict.READY_FOR_PHASE0),
        ("ready_for_phase0", ReviewVerdict.READY_FOR_PHASE0),
        ("phase 0", ReviewVerdict.READY_FOR_PHASE0),  # Common shorthand
        ("axiom conditional", ReviewVerdict.AXIOM_CONDITIONAL),
        ("axiom_conditional", ReviewVerdict.AXIOM_CONDITIONAL),
        ("conditional", ReviewVerdict.AXIOM_CONDITIONAL),  # If context is clear
        ("fundamentally flawed", ReviewVerdict.FUNDAMENTALLY_FLAWED),
        ("needs work", ReviewVerdict.NEEDS_WORK),
        ("viable", ReviewVerdict.VIABLE),
        ("promising", ReviewVerdict.PROMISING),
        ("unclear", ReviewVerdict.UNCLEAR),
    ]

    # Skip YAML frontmatter if present (between --- markers)
    content = critique_text
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            content = parts[2]  # Content after the second ---

    # Look for verdict lines - Gemini sometimes uses "Overall Assessment:" and sometimes "Verdict:"
    # Prioritize markdown headers (##) over inline text to get the reviewer's actual verdict
    verdict_indicators = [
        ("## verdict:", True),  # Markdown H2 header - highest priority
        ("## overall assessment:", True),  # Markdown H2 overall assessment - highest priority
        ("**verdict**:", True),  # Bold verdict - high priority
        ("overall assessment:", False),  # Standard format
        ("verdict:", False),  # Fallback
    ]

    # First pass: look for high-priority indicators (headers)
    for indicator, is_high_priority in verdict_indicators:
        if is_high_priority:
            for line in content.lower().split("\n"):
                if indicator in line:
                    for key, verdict in verdict_map:
                        if key in line:
                            return verdict

    # Second pass: look for lower-priority indicators
    for indicator, is_high_priority in verdict_indicators:
        if not is_high_priority:
            for line in content.lower().split("\n"):
                if indicator in line:
                    for key, verdict in verdict_map:
                        if key in line:
                            return verdict

    return None


def _load_meta_yaml(meta_path: Path) -> DocumentMetadata | None:
    """Load existing metadata if it exists."""
    if not meta_path.exists():
        return None

    with open(meta_path) as f:
        data = yaml.safe_load(f)
    return DocumentMetadata(**data)


def _save_meta_yaml(meta_path: Path, metadata: DocumentMetadata) -> None:
    """Save metadata to YAML file."""
    meta_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert to dict, handling datetime serialization
    data = metadata.model_dump(mode="json")

    with open(meta_path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)


def critique_with_tracking(
    file_path: str | Path,
    context: str,
    hint: str = "second_opinion",
    model: str | None = None,
    provider: str | None = None,
    provenance: Provenance | None = None,
    provenance_why: str | None = None,
    review_content_path: str | Path | None = None,
    reasoning_effort: str = "high",
) -> tuple[str, Path]:
    """
    Get critique and auto-save with proper tracking.

    This function:
    1. Gets a critique from the specified provider (Claude, Gemini, or GPT)
    2. Uses create_review to save with ID-based naming (<id>_review_<hint>_<seq>.md)
    3. Creates .meta.yaml for the critique
    4. Updates the source document's .meta.yaml with review pass info

    Args:
        file_path: Path to the document to critique (also where review is saved)
        context: Context about the document
        hint: Semantic hint for the filename (e.g., "yield_concerns", "initial_review")
        model: Model to use (default: from config)
        provider: Provider to use ("anthropic", "google", "openai"). Default: from config.
        provenance: Provenance for tracking (optional, creates default if not provided)
        provenance_why: Why this review is being created
        review_content_path: Alternative path for content to review (e.g., expanded version).
            If provided, this file's content is sent to the critic, but the review is
            still saved relative to file_path.
        reasoning_effort: For GPT only - "low", "medium", "high" (default), or "xhigh"

    Returns:
        Tuple of (critique_text, saved_critique_path)
    """
    from lib.create import create_review
    from lib.entities.review import ReviewType
    from lib.session import get_provenance

    path = Path(file_path)

    # Handle absolute vs relative paths
    if path.is_absolute():
        # Convert to relative path from REPO_ROOT
        try:
            path = path.relative_to(REPO_ROOT)
        except ValueError:
            pass  # Keep as-is if not under REPO_ROOT

    full_path = REPO_ROOT / path if not path.is_absolute() else path
    if not full_path.exists():
        raise FileNotFoundError(f"File not found: {full_path}")

    # Determine which file to actually read for the critique
    content_path = Path(review_content_path) if review_content_path else full_path
    if not content_path.exists():
        raise FileNotFoundError(f"Content file not found: {content_path}")

    # Get the critique with full response data
    document = content_path.read_text()
    response_data = get_second_opinion(
        document,
        context,
        model=model,
        provider=provider,
        return_full_response=True,
        reasoning_effort=reasoning_effort,
    )

    critique_text = response_data["text"]
    input_prompt = response_data["prompt"]
    actual_model = response_data["actual_model"]
    usage = response_data["usage"]

    # Parse verdict
    verdict = parse_verdict(critique_text)
    verdict_str = verdict.value if verdict else "unclear"

    # Create provenance if not provided
    if provenance is None:
        try:
            provenance = get_provenance(f"Getting second opinion on {path.name}")
        except Exception:
            # Session not initialized, create minimal provenance
            from lib.entities.base import Provenance

            provenance = Provenance(
                conversation_id="untracked",
                context_summary=f"Second opinion review of {path.name}",
                full_log_path="",
            )

    if provenance_why is None:
        provenance_why = f"Second opinion review of {path.name}"

    # Build summary with usage info
    usage_str = ""
    if usage:
        tokens = usage.get("totalTokenCount", "?")
        thoughts = usage.get("thoughtsTokenCount", 0)
        usage_str = f" | Tokens: {tokens} (thinking: {thoughts})"

    # Use create_review to handle all the tracking
    # Pass actual_model (from Gemini response) not requested model
    review = create_review(
        source_document=str(path),
        review_content=critique_text,
        review_type=ReviewType.SECOND_OPINION,
        provenance=provenance,
        provenance_why=provenance_why,
        hint=hint,
        model=actual_model,  # Use actual model from Gemini, not requested
        verdict=verdict_str,
        summary=f"Second opinion critique. Verdict: {verdict_str}{usage_str}",
        input_prompt=input_prompt,  # Save the full prompt sent to Gemini
    )

    # Return the critique text and path to the saved file
    critique_path = REPO_ROOT / review.document_path
    return critique_text, critique_path


if __name__ == "__main__":
    # Test with a simple document
    import sys

    if len(sys.argv) > 1:
        file_path = sys.argv[1]
        print(f"Critiquing: {file_path}")
        critique = critique_file(file_path)
        print(critique)
    else:
        print("Usage: python -m lib.second_opinion <file_path>")
