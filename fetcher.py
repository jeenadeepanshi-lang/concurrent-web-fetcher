"""Concurrent HTTP fetching engine with retries and backoff."""

import asyncio
import aiohttp

from webfetcher.models import FetchResult

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


async def fetch_url(
    session: aiohttp.ClientSession,
    url: str,
    semaphore: asyncio.Semaphore,
    max_retries: int = 2,
    timeout_seconds: float = 10.0,
    backoff_base: float = 0.5,
) -> FetchResult:
    """Fetch a single URL with retries and exponential backoff."""
    if max_retries < 0:
        raise ValueError("max_retries cannot be negative")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    if backoff_base < 0:
        raise ValueError("backoff_base cannot be negative")

    attempts = 0
    last_status: int | None = None
    error: str | None = None

    for attempt in range(max_retries + 1):
        attempts += 1
        try:
            timeout = aiohttp.ClientTimeout(total=timeout_seconds)
            async with semaphore:
                async with session.get(url, timeout=timeout) as response:
                    last_status = response.status
                    content = await response.text()

                    if 200 <= response.status < 300:
                        return FetchResult(
                            url=url,
                            status=response.status,
                            success=True,
                            content=content,
                            error=None,
                            attempts=attempts,
                        )

                    error = f"HTTP error: {response.status}"

                    if response.status not in RETRYABLE_STATUS_CODES:
                        return FetchResult(
                            url=url,
                            status=response.status,
                            success=False,
                            content=None,
                            error=error,
                            attempts=attempts,
                        )
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            error = f"{type(exc).__name__}: {exc}"

        if attempt < max_retries:
            delay = backoff_base * (2**attempt)
            await asyncio.sleep(delay)

    return FetchResult(
        url=url,
        status=last_status,
        success=False,
        content=None,
        error=error,
        attempts=attempts,
    )


async def fetch_many(
    urls: list[str],
    concurrency: int = 5,
    max_retries: int = 2,
    timeout_seconds: float = 10.0,
) -> list[FetchResult]:
    """Fetch multiple URLs concurrently."""
    if concurrency < 1:
        raise ValueError("concurrency must be at least 1")

    semaphore = asyncio.Semaphore(concurrency)

    async with aiohttp.ClientSession() as session:
        tasks = [
            fetch_url(
                session=session,
                url=url,
                semaphore=semaphore,
                max_retries=max_retries,
                timeout_seconds=timeout_seconds,
            )
            for url in urls
        ]
        results = await asyncio.gather(*tasks)

    return results
