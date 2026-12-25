"""Unit tests for the concurrent fetching engine."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from webfetcher.fetcher import fetch_many, fetch_url


def make_mock_response(status: int, text: str = "<html>OK</html>") -> MagicMock:
    """Create a mock aiohttp response usable with `async with`."""
    response = MagicMock()
    response.status = status
    response.text = AsyncMock(return_value=text)
    response.__aenter__ = AsyncMock(return_value=response)
    response.__aexit__ = AsyncMock(return_value=None)
    return response


@pytest.mark.asyncio
async def test_fetch_url_success() -> None:
    session = MagicMock(spec=aiohttp.ClientSession)
    session.get.return_value = make_mock_response(200, "<h1>Hello</h1>")
    semaphore = asyncio.Semaphore(1)

    result = await fetch_url(session, "https://example.com", semaphore, max_retries=2)

    assert result.success is True
    assert result.status == 200
    assert result.content == "<h1>Hello</h1>"
    assert result.error is None
    assert result.attempts == 1


@pytest.mark.asyncio
async def test_fetch_url_404_does_not_retry() -> None:
    session = MagicMock(spec=aiohttp.ClientSession)
    session.get.return_value = make_mock_response(404, "Not Found")
    semaphore = asyncio.Semaphore(1)

    result = await fetch_url(session, "https://example.com/missing", semaphore, max_retries=2)

    assert result.success is False
    assert result.status == 404
    assert result.content is None
    assert result.attempts == 1
    assert session.get.call_count == 1


@pytest.mark.asyncio
async def test_fetch_url_503_retries_and_preserves_status() -> None:
    session = MagicMock(spec=aiohttp.ClientSession)
    session.get.return_value = make_mock_response(503, "Service Unavailable")
    semaphore = asyncio.Semaphore(1)

    result = await fetch_url(
        session,
        "https://example.com/down",
        semaphore,
        max_retries=2,
        backoff_base=0.0,  # Keep unit tests instant
    )

    assert result.success is False
    assert result.status == 503
    assert result.attempts == 3
    assert session.get.call_count == 3


@pytest.mark.asyncio
async def test_fetch_url_timeout_retries() -> None:
    session = MagicMock(spec=aiohttp.ClientSession)
    session.get.side_effect = asyncio.TimeoutError("Request timed out")
    semaphore = asyncio.Semaphore(1)

    result = await fetch_url(
        session,
        "https://example.com/slow",
        semaphore,
        max_retries=2,
        backoff_base=0.0,
    )

    assert result.success is False
    assert result.status is None
    assert result.attempts == 3
    assert "TimeoutError" in (result.error or "")


@pytest.mark.asyncio
async def test_fetch_many_preserves_order() -> None:
    responses = [
        make_mock_response(200, "Page 1"),
        make_mock_response(404, "Missing"),
    ]
    mock_session = MagicMock(spec=aiohttp.ClientSession)
    mock_session.get.side_effect = responses
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=None)

    with patch("webfetcher.fetcher.aiohttp.ClientSession", return_value=mock_session):
        results = await fetch_many(
            ["https://example.com/1", "https://example.com/2"],
            concurrency=2,
            max_retries=0,
        )

    assert len(results) == 2
    assert results[0].url == "https://example.com/1"
    assert results[0].success is True
    assert results[1].url == "https://example.com/2"
    assert results[1].success is False
    assert results[1].status == 404


def test_fetch_url_invalid_params() -> None:
    session = MagicMock(spec=aiohttp.ClientSession)
    semaphore = asyncio.Semaphore(1)

    with pytest.raises(ValueError):
        asyncio.run(fetch_url(session, "https://example.com", semaphore, max_retries=-1))
