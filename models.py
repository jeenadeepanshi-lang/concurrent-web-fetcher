"""Data models used by the web fetcher."""

from dataclasses import dataclass


@dataclass
class FetchResult:
    """Represents the result of fetching one URL."""

    url: str
    status: int | None
    success: bool
    content: str | None
    error: str | None
    attempts: int
