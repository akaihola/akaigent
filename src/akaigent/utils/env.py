"""Helpers for environment variable parsing related to LLM providers."""

import os
from typing import Literal

from pydantic import BaseModel, ValidationError


class BaseProviderConfig(BaseModel):
    """Base config for any LLM provider."""

    provider_name: str
    api_key: str
    api_base: str | None = None


class OpenAIConfig(BaseProviderConfig):
    """Config for OpenAI."""

    provider_name: Literal["openai"] = "openai"
    api_base: str | None = None


class OpenRouterConfig(BaseProviderConfig):
    """Config for OpenRouter."""

    provider_name: Literal["openrouter"] = "openrouter"
    api_base: str


def get_llm_provider_config() -> OpenAIConfig | OpenRouterConfig:
    """Detects which LLM provider to use based on environment variables,
    validates required variables, and returns a config object.

    :raises ValueError: if required environment variables are missing or invalid
    :return: Provider config
    """
    use_openrouter = os.getenv("USE_OPENROUTER", "false").lower() == "true"

    if use_openrouter:
        api_key = os.getenv("OPENROUTER_API_KEY")
        api_base = os.getenv("OPENROUTER_API_BASE_URL")
        if not api_key or not api_base:
            raise ValueError(
                "Both OPENROUTER_API_KEY and OPENROUTER_API_BASE_URL must be set when USE_OPENROUTER=true",
            )
        try:
            return OpenRouterConfig(api_key=api_key, api_base=api_base)
        except ValidationError as e:
            raise ValueError(f"Invalid OpenRouter configuration: {e}") from e

    else:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY environment variable is required when USE_OPENROUTER is false",
            )
        try:
            return OpenAIConfig(api_key=api_key)
        except ValidationError as e:
            raise ValueError(f"Invalid OpenAI configuration: {e}") from e
