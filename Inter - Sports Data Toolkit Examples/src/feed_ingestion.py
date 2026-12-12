"""Read local, tabular candidate feeds in CSV, JSON, or XML format.

This adapter deliberately has no network access or credential handling. It is a
small portfolio example for bringing external, user-supplied files into a common
candidate table.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterator
import xml.etree.ElementTree as ET


class FeedError(ValueError):
    """Raised when a local feed cannot be read or normalized."""


def iter_batches(items: list[dict], batch_size: int = 500) -> Iterator[list[dict]]:
    """Yield bounded batches from an already parsed collection of records."""
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    for start in range(0, len(items), batch_size):
        yield items[start:start + batch_size]


def _read_json(path: Path) -> list[dict]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise FeedError(f"Cannot read JSON feed {path.name}: {exc}") from exc
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        records = payload.get("players", payload.get("records"))
    else:
        records = None
    if not isinstance(records, list) or not all(isinstance(row, dict) for row in records):
        raise FeedError("JSON feed must be a list of objects or contain a 'players'/'records' list")
    return records


def _read_xml(path: Path) -> list[dict]:
    # ElementTree parses local XML; no external entities or network resources are loaded.
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as exc:
        raise FeedError(f"Cannot read XML feed {path.name}: {exc}") from exc
    record_nodes = [node for node in root if len(node)]
    if not record_nodes:
        raise FeedError("XML feed must contain record elements with child fields")
    return [{child.tag: child.text for child in node} for node in record_nodes]


def read_candidate_feed(path: str | Path, batch_size: int = 500):
    """Return records from a local CSV, JSON, or XML feed as a DataFrame."""
    import pandas as pd

    feed_path = Path(path).expanduser()
    if not feed_path.is_file():
        raise FeedError(f"Feed file does not exist: {feed_path}")
    suffix = feed_path.suffix.lower()
    try:
        if suffix == ".csv":
            with feed_path.open("r", encoding="utf-8-sig", newline="") as handle:
                records = list(csv.DictReader(handle))
        elif suffix == ".json":
            records = _read_json(feed_path)
        elif suffix == ".xml":
            records = _read_xml(feed_path)
        else:
            raise FeedError("Unsupported feed format; use .csv, .json, or .xml")
    except OSError as exc:
        raise FeedError(f"Cannot open feed {feed_path.name}: {exc}") from exc

    if not records:
        raise FeedError("Feed contains no records")
    batches = list(iter_batches(records, batch_size=batch_size))
    return pd.concat([pd.DataFrame(batch) for batch in batches], ignore_index=True)
