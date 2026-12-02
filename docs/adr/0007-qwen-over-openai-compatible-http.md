# ADR 0007: Call Qwen through DashScope's OpenAI-compatible endpoint with httpx

Status: Accepted (not yet validated at runtime)

## Context
The generation model is Qwen. The vendor SDK and an OpenAI-style client are both options.

## Decision
Use plain `httpx` against `{QWEN_BASE_URL}/chat/completions`. The base URL is configurable because DashScope keys are region-specific (Singapore, Beijing, US, Hong Kong) and a mismatched region returns 401. Non-streaming calls retry on transport errors, 429 and 5xx; streaming calls are not retried, since restarting would duplicate tokens already sent to the client.

## Consequences
+ One small, dependency-light client that works for any OpenAI-compatible provider by changing the base URL and model.
- We own the SSE parsing and error mapping instead of getting them from an SDK.
- No provider-specific features (tool calling, vendor-side search) are used.
