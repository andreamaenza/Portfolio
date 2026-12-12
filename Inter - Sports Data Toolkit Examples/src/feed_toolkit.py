"""Clean-room examples of reusable helpers for sports-data feed workflows.

These generic utilities illustrate common ingestion and transformation patterns.
They are not the original code or internal feed contract of any organization.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import Any
import xml.etree.ElementTree as ET


def batches(items: Iterable[Any], size: int) -> Iterator[list[Any]]:
    """Yield bounded batches from any iterable."""
    if size < 1:
        raise ValueError("size must be positive")
    batch: list[Any] = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def get_nested(record: Mapping[str, Any], path: str, default: Any = None) -> Any:
    """Read a dot-separated path from nested mapping records."""
    value: Any = record
    for part in path.split("."):
        if not isinstance(value, Mapping) or part not in value:
            return default
        value = value[part]
    return value


def map_fields(record: Mapping[str, Any], field_map: Mapping[str, str]) -> dict[str, Any]:
    """Project a source record onto a canonical field map (canonical: source path)."""
    return {canonical: get_nested(record, source_path) for canonical, source_path in field_map.items()}


def xml_records(xml_text: str, record_tag: str) -> list[dict[str, Any]]:
    """Convert matching XML child elements into flat dictionaries."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid XML payload: {exc}") from exc
    records = []
    for node in root.iter(record_tag):
        records.append({child.tag: child.text for child in node})
    return records


def paged_records(fetch_page: Callable[[int], Mapping[str, Any]], *,
                  items_key: str = "items", next_key: str = "next_page") -> Iterator[dict[str, Any]]:
    """Yield records while a caller-supplied page function returns a next page number.

    Authentication, transport, retries, rate limits, and endpoint details belong
    to the caller and are intentionally not part of this illustrative helper.
    """
    page = 1
    seen_pages: set[int] = set()
    while page is not None:
        if page in seen_pages:
            raise ValueError("Pagination cycle detected")
        seen_pages.add(page)
        payload = fetch_page(page)
        items = payload.get(items_key, [])
        if not isinstance(items, list):
            raise ValueError(f"'{items_key}' must contain a list")
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Each page item must be an object")
            yield item
        next_page = payload.get(next_key)
        if next_page is not None and (not isinstance(next_page, int) or next_page < 1):
            raise ValueError(f"'{next_key}' must be a positive page number or null")
        page = next_page


def merge_by_key(existing: Iterable[Mapping[str, Any]],
                 incoming: Iterable[Mapping[str, Any]], key: str) -> list[dict[str, Any]]:
    """Return a deterministic key-based merge; incoming records replace old ones."""
    merged: dict[Any, dict[str, Any]] = {}
    for record in existing:
        if key not in record:
            raise ValueError(f"Existing record is missing key '{key}'")
        merged[record[key]] = dict(record)
    for record in incoming:
        if key not in record:
            raise ValueError(f"Incoming record is missing key '{key}'")
        merged[record[key]] = dict(record)
    return list(merged.values())
