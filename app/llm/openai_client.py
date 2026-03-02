from __future__ import annotations

import logging

import httpx
import openai
from openai import AsyncOpenAI
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings

logger = logging.getLogger(__name__)


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, openai.RateLimitError):
        return True
    if isinstance(exc, openai.APIStatusError) and exc.status_code >= 500:
        return True
    if isinstance(exc, openai.APIConnectionError):
        return True
    return False


_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        settings = get_settings()
        kwargs: dict = {"api_key": settings.openai_api_key}
        if settings.openai_base_url:
            kwargs["base_url"] = settings.openai_base_url
        if settings.proxy_url:
            kwargs["http_client"] = httpx.AsyncClient(proxy=settings.proxy_url)
        _client = AsyncOpenAI(**kwargs)
    return _client


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=60),
    retry=retry_if_exception(_is_retryable),
    reraise=True,
)
async def generate_report(system_prompt: str, user_input: str) -> str:
    client = _get_client()
    settings = get_settings()

    response = await client.responses.create(
        model=settings.openai_model,
        instructions=system_prompt,
        input=user_input,
        store=False,
        reasoning={"effort": "medium"},
    )

    text = response.output_text
    logger.info("OpenAI response received, length=%d chars", len(text))
    return text
