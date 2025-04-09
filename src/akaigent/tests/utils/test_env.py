import pytest

from akaigent.utils.env import OpenAIConfig, OpenRouterConfig, get_llm_provider_config


def test_openrouter_enabled_all_vars(monkeypatch):
    monkeypatch.setenv("USE_OPENROUTER", "true")
    monkeypatch.setenv("OPENROUTER_API_KEY", "router-key")
    monkeypatch.setenv("OPENROUTER_API_BASE_URL", "https://router.api")

    config = get_llm_provider_config()
    assert isinstance(config, OpenRouterConfig)
    assert config.api_key == "router-key"
    assert config.api_base == "https://router.api"


def test_openrouter_enabled_missing_vars(monkeypatch):
    monkeypatch.setenv("USE_OPENROUTER", "true")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_BASE_URL", raising=False)

    with pytest.raises(ValueError) as e:
        get_llm_provider_config()
    assert "OPENROUTER_API_KEY" in str(e.value) or "OPENROUTER_API_BASE_URL" in str(
        e.value,
    )


def test_openai_enabled_with_key(monkeypatch):
    monkeypatch.setenv("USE_OPENROUTER", "false")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")

    config = get_llm_provider_config()
    assert isinstance(config, OpenAIConfig)
    assert config.api_key == "openai-key"
    assert config.api_base is None


def test_openai_enabled_missing_key(monkeypatch):
    monkeypatch.setenv("USE_OPENROUTER", "false")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(ValueError) as e:
        get_llm_provider_config()
    assert "OPENAI_API_KEY" in str(e.value)
