"""Command-line interface for the concurrent web fetcher."""

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from webfetcher.fetcher import fetch_many


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="webfetcher",
        description="Fetch multiple URLs concurrently with retries and JSON output.",
    )
    parser.add_argument(
        "urls",
        nargs="+",
        help="One or more URLs to fetch.",
    )
    parser.add_argument(
        "-c",
        "--concurrency",
        type=int,
        default=5,
        help="Maximum number of concurrent requests (default: 5).",
    )
    parser.add_argument(
        "-r",
        "--retries",
        type=int,
        default=2,
        help="Maximum retry attempts per failed request (default: 2).",
    )
    parser.add_argument(
        "-t",
        "--timeout",
        type=float,
        default=10.0,
        help="Request timeout in seconds (default: 10.0).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional path to save results as JSON.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Entry point for the webfetcher CLI."""
    args = parse_args(argv)

    results = asyncio.run(
        fetch_many(
            urls=args.urls,
            concurrency=args.concurrency,
            max_retries=args.retries,
            timeout_seconds=args.timeout,
        )
    )

    payload = [asdict(result) for result in results]
    json_text = json.dumps(payload, indent=2)

    if args.output is not None:
        args.output.write_text(json_text, encoding="utf-8")
        print(f"Saved {len(results)} results to {args.output}")
    else:
        print(json_text)
