from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from .config import get_settings
from .provider import get_provider

log = logging.getLogger("manatee.upstream")

# Ошибки установки соединения — безопасно ретраить, тело запроса ещё не ушло.
_RETRYABLE = (
    httpx.ConnectError,
    httpx.ConnectTimeout,
    httpx.PoolTimeout,
)


def http_client() -> httpx.AsyncClient:
    s = get_settings()
    return httpx.AsyncClient(
        timeout=httpx.Timeout(s.upstream_timeout, connect=s.upstream_connect_timeout)
    )


def chat_url() -> str:
    return get_provider().chat_completions_url()


def upstream_headers() -> dict[str, str]:
    return get_provider().request_headers()


async def post_chat(
    client: httpx.AsyncClient,
    body: dict[str, Any],
    *,
    retries: int | None = None,
) -> httpx.Response:
    """POST на активный апстрим с ретраями на ошибки соединения."""
    s = get_settings()
    attempts = (s.upstream_retries if retries is None else retries) + 1
    headers = upstream_headers()

    last: Exception | None = None
    for attempt in range(attempts):
        try:
            return await client.post(chat_url(), json=body, headers=headers)
        except _RETRYABLE as e:
            last = e
            if attempt + 1 >= attempts:
                break
            delay = 0.5 * (2**attempt)
            log.warning(
                "upstream connect failed (%s), retry %d/%d in %.1fs",
                type(e).__name__,
                attempt + 1,
                attempts - 1,
                delay,
            )
            await asyncio.sleep(delay)

    assert last is not None
    raise last
