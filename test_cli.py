"""Unit tests for the webfetcher CLI."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from webfetcher.cli import main, parse_args
from webfetcher.models import FetchResult


def test_parse_args_defaults() -> None:
    args = parse_args(["https://example.com"])
    assert args.urls == ["https://example.com"]
    assert args.concurrency == 5
    assert args.retries == 2
    assert args.timeout == 10.0
    assert args.output is None


def test_cli_writes_json_file(tmp_path: Path) -> None:
    output_file = tmp_path / "results.json"
    fake_results = [
        FetchResult(
            url="https://example.com",
            status=200,
            success=True,
            content="<h1>OK</h1>",
            error=None,
            attempts=1,
        )
    ]

    with patch("webfetcher.cli.fetch_many", new=AsyncMock(return_value=fake_results)):
        main(["https://example.com", "-c", "3", "-o", str(output_file)])

    assert output_file.exists()
    data = json.loads(output_file.read_text(encoding="utf-8"))
    assert len(data) == 1
    assert data[0]["url"] == "https://example.com"
    assert data[0]["status"] == 200
    assert data[0]["success"] is True
