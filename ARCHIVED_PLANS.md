# Archived Plans

---

## Plan: Deduplicate OpenRouter/OpenAI Environment Variable Handling

**Completed:** 2025-04-08
**Original filename:** PLAN_OPENROUTER_SUPPORT.md

---

# Refactoring Plan: Deduplicate OpenRouter/OpenAI Environment Variable Handling

## Background

Currently, both `src/akaigent/cli.py` and `src/akaigent/agent.py` contain **duplicated logic** to:

- Detect if OpenRouter or OpenAI should be used
- Validate required environment variables
- Extract API keys and base URLs

This duplication complicates maintenance and extension.

---

## Goals

- **Eliminate duplication** by centralizing environment variable parsing
- **Simplify** CLI and agent initialization code
- **Make it easy to add future providers** (e.g., Anthropic, Gemini)
- **Ensure robust validation** with clear error messages
- **Maintain existing behavior** for OpenRouter and OpenAI

---

## Design

### New Module

- Create: `src/akaigent/utils/env.py`
- Purpose: Centralize LLM provider environment variable parsing

### Pydantic Models

```python
from pydantic import BaseModel
from typing import Optional, Literal

class BaseProviderConfig(BaseModel):
    provider_name: str
    api_key: str
    api_base: Optional[str] = None

class OpenAIConfig(BaseProviderConfig):
    provider_name: Literal["openai"]

class OpenRouterConfig(BaseProviderConfig):
    provider_name: Literal["openrouter"]
    api_base: str  # required
```

---

### Main Function

```python
def get_llm_provider_config() -> BaseProviderConfig:
    """
    Detects which LLM provider to use based on environment variables,
    validates required variables, and returns a config object.

    :raises ValueError: if required environment variables are missing
    :return: Provider config
    """
```

- Checks `USE_OPENROUTER`
- If true:
  - Requires `OPENROUTER_API_KEY` and `OPENROUTER_API_BASE_URL`
  - Returns `OpenRouterConfig`
- Else:
  - Requires `OPENAI_API_KEY`
  - Returns `OpenAIConfig`
- Designed to be **easily extended** for other providers

---

### Usage

```python
from akaigent.utils.env import get_llm_provider_config

config = get_llm_provider_config()
api_key = config.api_key
api_base = config.api_base
provider = config.provider_name
```

---

## Testing

- Add unit tests in `tests/utils/test_env.py`
- Cover cases:
  - OpenRouter enabled, all vars set
  - OpenRouter enabled, missing vars
  - OpenRouter disabled, OpenAI key set
  - OpenRouter disabled, missing OpenAI key
- Future: extend tests for new providers

---

## Mermaid Diagram

```mermaid
flowchart TD
    A[Start] --> B{USE_OPENROUTER=true?}
    B -- Yes --> C[Check OPENROUTER_API_KEY & OPENROUTER_API_BASE_URL]
    C -- Both set --> D[Return OpenRouterConfig]
    C -- Missing --> E[Raise error]
    B -- No --> F[Check OPENAI_API_KEY]
    F -- Set --> G[Return OpenAIConfig]
    F -- Missing --> H[Raise error]
```

---

## Next Steps

- Implement `src/akaigent/utils/env.py`
- Refactor `cli.py` and `agent.py` to use the helper
- Add unit tests
- Verify existing tests pass
- Update documentation if needed
- Mark task as complete in `TASK.md`