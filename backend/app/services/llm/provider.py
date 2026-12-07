"""LLM Provider abstraction for Qwen (DashScope OpenAI-compatible API)"""

import json
import logging
from dataclasses import dataclass
from typing import AsyncGenerator, Optional

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """The LLM call failed in a way retrying will not fix (bad key, bad request, ...)"""


class LLMTransientError(LLMError):
    """The LLM call failed in a way that is worth retrying (HTTP 429 / 5xx)"""


@dataclass
class LLMResponse:
    """Structured LLM response"""

    content: str
    token_usage: dict
    model: str
    finish_reason: str


class QwenProvider:
    """
    Async client for Qwen models via DashScope's OpenAI-compatible endpoint.

    Features:
    - Streaming support (SSE)
    - Exponential backoff retries for non-streaming calls
    - Timeout management
    - Token usage tracking (non-streaming)
    """

    def __init__(self):
        self.api_key = settings.DASHSCOPE_API_KEY
        self.base_url = settings.QWEN_BASE_URL.rstrip("/")
        self.model = settings.QWEN_MODEL
        self.max_tokens = settings.LLM_MAX_TOKENS
        self.temperature = settings.LLM_TEMPERATURE
        self.timeout = settings.LLM_TIMEOUT_SECONDS

    def _request_parts(
        self,
        messages: list[dict],
        stream: bool,
        temperature: Optional[float],
        max_tokens: Optional[int],
    ) -> tuple[str, dict, dict]:
        """Build (url, headers, payload) for a chat completion request"""
        if not self.api_key:
            raise LLMError("DASHSCOPE_API_KEY is not set")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
            # `is None` checks: a temperature of 0.0 is a valid override
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
        }
        return f"{self.base_url}/chat/completions", headers, payload

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.TransportError, LLMTransientError)),
        reraise=True,
    )
    async def chat_completion(
        self,
        messages: list[dict],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        """
        Send a non-streaming chat completion request to Qwen.

        Retries transport errors, HTTP 429 and HTTP 5xx with exponential backoff.
        """
        url, headers, payload = self._request_parts(messages, False, temperature, max_tokens)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(url, headers=headers, json=payload)

        self._raise_for_status(response.status_code, response.text)
        return self._parse_response(response.json())

    async def stream_with_retry(
        self,
        messages: list[dict],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream a chat completion token by token.

        Not retried: once tokens have been yielded to the caller, restarting would
        duplicate output. Errors surface as LLMError / httpx errors.
        """
        url, headers, payload = self._request_parts(messages, True, temperature, max_tokens)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                if response.status_code != 200:
                    body = (await response.aread()).decode("utf-8", errors="replace")
                    self._raise_for_status(response.status_code, body)

                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line.startswith("data:"):
                        continue

                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break

                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError as e:
                        logger.warning(f"Failed to parse SSE data: {e}")
                        continue

                    choices = data.get("choices") or []
                    if choices:
                        content = (choices[0].get("delta") or {}).get("content")
                        if content:
                            yield content

    async def generate_with_retry(self, messages: list[dict], **kwargs) -> LLMResponse:
        """Convenience method for non-streaming generation with retries"""
        return await self.chat_completion(messages, **kwargs)

    @staticmethod
    def _raise_for_status(status_code: int, body: str) -> None:
        """Map HTTP errors onto LLMError (permanent) / LLMTransientError (retryable)"""
        if status_code == 200:
            return
        logger.error(f"Qwen API error: {status_code} - {body[:500]}")
        if status_code == 429 or status_code >= 500:
            raise LLMTransientError(f"Qwen API error: {status_code}")
        raise LLMError(f"Qwen API error: {status_code}")

    def _parse_response(self, data: dict) -> LLMResponse:
        """Parse non-streaming response"""
        choices = data.get("choices", [])
        usage = data.get("usage") or {}

        if not choices:
            raise LLMError("No choices in LLM response")

        choice = choices[0]
        message = choice.get("message") or {}

        return LLMResponse(
            content=message.get("content") or "",
            token_usage={
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0),
            },
            model=data.get("model", self.model),
            finish_reason=choice.get("finish_reason") or "stop",
        )
