"""API configuration management for Health-Repo.

Provides Pydantic models for API configuration and utilities for loading
configuration from api_config.yaml and environment variables.

Usage:
    from lib.api_config import load_api_config, get_model_config

    # Load full config
    config = load_api_config()

    # Get model config for a task
    model = get_model_config("primary")
    # Returns: ModelConfig(provider="anthropic", model="claude-opus-4-6", ...)

    # Get extended roles defined in YAML (aggregator, etc.)
    agg = get_model_config("aggregator")
"""

import os
from enum import Enum
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).parent.parent
CONFIG_PATH = REPO_ROOT / "api_config.yaml"
ENV_PATH = REPO_ROOT / ".env"


class Provider(str, Enum):
    """Supported API providers."""

    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    OPENAI = "openai"


class ModelConfig(BaseModel):
    """Configuration for a specific model."""

    provider: Provider
    model: str
    max_tokens: int = 8192
    temperature: float = 0.7
    # Anthropic only: model to retry on when `model` returns stop_reason == "refusal".
    # Fable 5's safety classifiers sometimes decline biology/medicine prompts, which is
    # most of this repo. See lib/anthropic_fallback.py.
    fallback_model: str | None = None
    # Extended thinking for Claude
    thinking_budget: int | None = None
    # Anthropic output_config.effort (low, medium, high, xhigh, max).
    # Per the user 2026-08-16: xhigh for important work (tri-review / second opinion),
    # medium-high for routine. AVOID "max" -- currently performs worse than xhigh.
    # NB the pinned SDK (0.75.0) has no typed `output_config` kwarg; callers must send it
    # via extra_body={"output_config": {"effort": ...}}.
    effort: str | None = None
    # Thinking level for Gemini (none, minimal, low, medium, high)
    thinking_level: str | None = None
    # Reasoning effort for GPT (low, medium, high, xhigh)
    reasoning_effort: str | None = None


class ProviderSettings(BaseModel):
    """Provider-specific settings."""

    max_tokens: int = 8192
    temperature: float = 0.7


class TaskOverride(BaseModel):
    """Task-specific configuration overrides."""

    temperature: float | None = None
    max_tokens: int | None = None
    model: str | None = None


class ModelsConfig(BaseModel):
    """Configuration for all model roles."""

    primary: ModelConfig
    critic: ModelConfig  # Default critic (Gemini)
    critic_gpt: ModelConfig | None = None  # GPT critic
    critic_claude: ModelConfig | None = None  # Claude critic
    aggregator: ModelConfig | None = None  # Tri-review aggregation
    fast: ModelConfig
    image: ModelConfig | None = None
    image_generation: ModelConfig | None = None
    embedding: ModelConfig | None = None


class APIConfig(BaseModel):
    """Full API configuration."""

    models: ModelsConfig
    providers: dict[str, ProviderSettings] = Field(default_factory=dict)
    task_overrides: dict[str, TaskOverride] = Field(default_factory=dict)

    # API keys loaded from environment
    anthropic_api_key: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None


def load_api_config() -> APIConfig:
    """
    Load API configuration from api_config.yaml and environment variables.

    Returns:
        Fully loaded APIConfig with API keys from environment
    """
    # Load environment variables from .env
    load_dotenv(ENV_PATH)

    # Load YAML config
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"API config not found at {CONFIG_PATH}")

    with open(CONFIG_PATH) as f:
        raw_config = yaml.safe_load(f)

    # Parse models config
    models_raw = raw_config.get("models", {})
    providers_raw = raw_config.get("providers", {})

    # Build model configs with provider defaults
    def build_model_config(role_config: dict) -> ModelConfig:
        provider = role_config["provider"]
        provider_defaults = providers_raw.get(provider, {})
        return ModelConfig(
            provider=provider,
            model=role_config["model"],
            max_tokens=provider_defaults.get("max_tokens", 8192),
            temperature=provider_defaults.get("temperature", 0.7),
            fallback_model=role_config.get("fallback_model"),
            thinking_budget=role_config.get("thinking_budget"),
            effort=role_config.get("effort"),
            thinking_level=role_config.get("thinking_level"),
            reasoning_effort=role_config.get("reasoning_effort"),
        )

    models = ModelsConfig(
        primary=build_model_config(models_raw["primary"]),
        critic=build_model_config(models_raw["critic"]),
        critic_gpt=build_model_config(models_raw["critic_gpt"])
        if "critic_gpt" in models_raw
        else None,
        critic_claude=build_model_config(models_raw["critic_claude"])
        if "critic_claude" in models_raw
        else None,
        aggregator=build_model_config(models_raw["aggregator"])
        if "aggregator" in models_raw
        else None,
        fast=build_model_config(models_raw["fast"]),
        image=build_model_config(models_raw["image"]) if "image" in models_raw else None,
        image_generation=build_model_config(models_raw["image_generation"])
        if "image_generation" in models_raw
        else None,
        embedding=build_model_config(models_raw["embedding"])
        if "embedding" in models_raw
        else None,
    )

    # Parse provider settings
    providers = {k: ProviderSettings(**v) for k, v in providers_raw.items()}

    # Parse task overrides
    task_overrides = {k: TaskOverride(**v) for k, v in raw_config.get("task_overrides", {}).items()}

    return APIConfig(
        models=models,
        providers=providers,
        task_overrides=task_overrides,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
        gemini_api_key=os.getenv("GEMINI_API_KEY"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
    )


def get_model_config(role: str, task: str | None = None) -> ModelConfig:
    """
    Get model configuration for a specific role, with optional task overrides.

    Args:
        role: Model role ("primary", "critic", "critic_claude", "critic_gpt",
              "aggregator", "fast", "embedding", or any role defined in api_config.yaml)
        task: Optional task name to apply overrides ("brainstorming", "critique", etc.)

    Returns:
        ModelConfig with any applicable overrides applied
    """
    config = load_api_config()

    # First try the fixed ModelsConfig attributes
    base = getattr(config.models, role, None)

    # If not found, check raw YAML config for additional roles
    if base is None:
        with open(CONFIG_PATH) as f:
            raw_config = yaml.safe_load(f)

        models_raw = raw_config.get("models", {})
        providers_raw = raw_config.get("providers", {})

        if role not in models_raw:
            available = list(models_raw.keys())
            raise ValueError(f"Unknown model role: {role}. Available: {available}")

        role_config = models_raw[role]
        provider = role_config["provider"]
        provider_defaults = providers_raw.get(provider, {})

        base = ModelConfig(
            provider=provider,
            model=role_config["model"],
            max_tokens=provider_defaults.get("max_tokens", 8192),
            temperature=provider_defaults.get("temperature", 0.7),
            fallback_model=role_config.get("fallback_model"),
            thinking_budget=role_config.get("thinking_budget"),
            effort=role_config.get("effort"),
            thinking_level=role_config.get("thinking_level"),
            reasoning_effort=role_config.get("reasoning_effort"),
        )

    # Apply task overrides if specified
    if task and task in config.task_overrides:
        override = config.task_overrides[task]
        return ModelConfig(
            provider=base.provider,
            model=override.model or base.model,
            fallback_model=base.fallback_model,
            effort=base.effort,
            max_tokens=override.max_tokens or base.max_tokens,
            temperature=override.temperature
            if override.temperature is not None
            else base.temperature,
            thinking_budget=base.thinking_budget,
            thinking_level=base.thinking_level,
            reasoning_effort=base.reasoning_effort,
        )

    return base


def get_critic_config(provider: Provider | str | None = None) -> ModelConfig:
    """
    Get critic model config for a specific provider.

    Args:
        provider: Provider enum or string ("anthropic", "google", "openai").
            If None, returns the default critic (Gemini).

    Returns:
        ModelConfig for the critic role with that provider
    """
    config = load_api_config()

    if provider is None:
        return config.models.critic

    if isinstance(provider, str):
        provider = Provider(provider)

    if provider == Provider.ANTHROPIC:
        if config.models.critic_claude:
            return config.models.critic_claude
        # Fallback to primary if no critic_claude defined
        return config.models.primary
    elif provider == Provider.OPENAI:
        if config.models.critic_gpt:
            return config.models.critic_gpt
        raise ValueError("No critic_gpt config defined in api_config.yaml")
    else:
        # Default to Gemini
        return config.models.critic


def get_api_key(provider: Provider | str) -> str | None:
    """
    Get API key for a provider.

    Args:
        provider: Provider enum or string name

    Returns:
        API key or None if not set
    """
    config = load_api_config()

    if isinstance(provider, str):
        provider = Provider(provider)

    return {
        Provider.ANTHROPIC: config.anthropic_api_key,
        Provider.GOOGLE: config.gemini_api_key,
        Provider.OPENAI: config.openai_api_key,
    }.get(provider)
