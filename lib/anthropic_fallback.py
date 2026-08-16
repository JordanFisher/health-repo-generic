"""Refusal-fallback wrapper for Anthropic calls.

Why this exists
---------------
Claude Fable 5 runs safety classifiers that can decline a request outright. When that
happens the API still returns HTTP 200, but with ``stop_reason == "refusal"`` and
(usually) an empty ``content`` array. **This repo is entirely biology/medicine**, which is
exactly the adjacent-to-sensitive territory where false-positive refusals show up — a
genetics scan, a drug-interaction question, or a dosing analysis can trip a classifier
that a coding task never would.

So per the user's directive (2026-08-16): run Fable as the primary engine, and fall back to
Claude Opus 5 on refusal. Opus 5 does not carry the same classifier behavior and is the
bio-safe second engine.

Implementation note: this does **client-side** retry rather than the server-side
``fallbacks`` beta. The pinned SDK (anthropic 0.75.0) predates that parameter, and a
client-side retry keeps us independent of SDK version drift. If the SDK is upgraded, the
server-side beta would be marginally cheaper (it avoids re-sending the prompt), but the
behavior is the same.

Usage -- always take both ids from api_config.yaml, never hardcode them::

    from lib.anthropic_fallback import stream_with_refusal_fallback
    from lib.api_config import get_model_config

    cfg = get_model_config("critic_claude")
    result = stream_with_refusal_fallback(
        client,
        model=cfg.model,
        fallback_model=cfg.fallback_model,
        max_tokens=64000,
        thinking={"type": "adaptive"},
        messages=[{"role": "user", "content": prompt}],
    )
    print(result.model_used, result.fell_back)
"""

from dataclasses import dataclass
from typing import Any

__all__ = ["FallbackResult", "RefusalError", "stream_with_refusal_fallback"]


class RefusalError(RuntimeError):
    """Raised when both the primary model and its fallback refuse the request."""


@dataclass
class FallbackResult:
    """Outcome of a call that may have fallen back to a second model."""

    response: Any
    """The raw final Message object from the SDK."""

    text: str
    """Concatenated text blocks from the response."""

    model_used: str
    """Which model actually produced ``text``."""

    fell_back: bool
    """True if the primary model refused and the fallback produced the result."""

    refusal_details: Any = None
    """``stop_details`` from the primary model's refusal, if there was one."""


def _extract_text(response: Any) -> str:
    """Concatenate the text blocks of a Message, ignoring thinking blocks."""
    parts = [b.text for b in response.content if getattr(b, "type", None) == "text"]
    return "\n".join(parts)


def _stream_once(client: Any, **kwargs: Any) -> Any:
    """Run one streaming request and return the final Message."""
    with client.messages.stream(**kwargs) as stream:
        for _event in stream:
            pass
        return stream.get_final_message()


def stream_with_refusal_fallback(
    client: Any,
    *,
    model: str,
    fallback_model: str | None = None,
    verbose: bool = True,
    **kwargs: Any,
) -> FallbackResult:
    """Stream a message, retrying on a different model if the first one refuses.

    Args:
        client: An ``anthropic.Anthropic`` instance.
        model: Primary model id (e.g. ``claude-fable-5``).
        fallback_model: Model to retry on if the primary returns
            ``stop_reason == "refusal"``. If None, a refusal raises instead.
        verbose: Print a line to stderr when a fallback fires (so review transcripts
            record which engine actually answered).
        **kwargs: Passed through to ``client.messages.stream`` (max_tokens, thinking,
            messages, system, ...).

    Returns:
        FallbackResult with the text and which model produced it.

    Raises:
        RefusalError: if the primary refused and there is no fallback, or if the
            fallback also refused.
    """
    import sys

    response = _stream_once(client, model=model, **kwargs)

    if response.stop_reason != "refusal":
        return FallbackResult(
            response=response,
            text=_extract_text(response),
            model_used=model,
            fell_back=False,
        )

    # Primary refused. Any already-streamed output is discarded: a mid-stream refusal
    # bills the partial output but that output must not be used.
    details = getattr(response, "stop_details", None)

    if not fallback_model:
        raise RefusalError(
            f"{model} refused the request (stop_details={details!r}) and no "
            f"fallback_model was configured."
        )

    if verbose:
        print(
            f"[refusal-fallback] {model} declined (stop_details={details!r}); "
            f"retrying on {fallback_model}",
            file=sys.stderr,
        )

    fallback_response = _stream_once(client, model=fallback_model, **kwargs)

    if fallback_response.stop_reason == "refusal":
        raise RefusalError(
            f"Both {model} and fallback {fallback_model} refused the request "
            f"(primary stop_details={details!r}, "
            f"fallback stop_details={getattr(fallback_response, 'stop_details', None)!r})."
        )

    return FallbackResult(
        response=fallback_response,
        text=_extract_text(fallback_response),
        model_used=fallback_model,
        fell_back=True,
        refusal_details=details,
    )
