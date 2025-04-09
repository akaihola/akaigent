# Plan: Add OpenRouter Model Support (Dependencies + Config)

## 1. Dependencies

- The project **already includes** `openai>=1.0.0` and `httpx`, which are sufficient for OpenRouter API compatibility.
- **No new packages are strictly required.**
- Optionally, ensure `openai` is kept up-to-date (already `>=1.0.0` is fine).

## 2. Environment Variables

Add support for these new environment variables:

| Variable Name             | Purpose                                               | Default / Notes                                  |
|---------------------------|--------------------------------------------------------|-------------------------------------------------|
| `OPENROUTER_API_KEY`      | API key for OpenRouter                                | Optional, used if targeting OpenRouter          |
| `OPENROUTER_API_BASE_URL` | Base URL for OpenRouter API (e.g., `https://openrouter.ai/api/v1`) | Optional, used if targeting OpenRouter          |
| `USE_OPENROUTER`          | Boolean flag (`true`/`false`) to switch between OpenAI and OpenRouter | Defaults to `false` (use OpenAI)                |

Update `.env.example` accordingly.

## 3. Configuration Logic

In the agent initialization (likely in `agent_dependencies.py` or similar):

- **If `USE_OPENROUTER=true`:**
  - Use `OPENROUTER_API_KEY` as the API key.
  - Set the OpenAI client `api_base` to `OPENROUTER_API_BASE_URL`.
- **Else:**
  - Use `OPENAI_API_KEY` and default OpenAI base URL.

This allows **switching between OpenAI and OpenRouter** without code changes, just by environment variables.

## 4. Update Documentation

- Update `README.md`:
  - Explain OpenRouter support.
  - List new environment variables.
  - Provide example `.env` snippet.
- Update `.env.example` with placeholders for new variables.

## 5. Update `TASK.md`

Add this task under **In Progress**:

```
- [ ] Add support for OpenRouter models
  - [ ] Add environment variables OPENROUTER_API_KEY, OPENROUTER_API_BASE_URL, USE_OPENROUTER
  - [ ] Update agent initialization to switch between OpenAI and OpenRouter
  - [ ] Update documentation and .env.example
```

## 6. Testing

- Add unit tests to verify:
  - Correct API key and base URL are used based on `USE_OPENROUTER`.
  - Edge cases: missing keys, invalid URLs.
  - Failure cases: invalid API key, network errors.

## 7. Mermaid Diagram

```mermaid
flowchart TD
    A[Start] --> B{USE_OPENROUTER=true?}
    B -- Yes --> C[Set API key = OPENROUTER_API_KEY]
    C --> D[Set API base = OPENROUTER_API_BASE_URL]
    D --> E[Initialize OpenAI client]
    B -- No --> F[Set API key = OPENAI_API_KEY]
    F --> G[Use default OpenAI API base]
    G --> E
    E --> H[Use LLM / Embeddings]