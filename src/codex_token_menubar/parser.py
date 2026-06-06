from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Iterator

from codex_token_menubar.models import TokenEvent, TokenUsage


UUID_RE = re.compile(
    r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
    re.IGNORECASE,
)


def parse_timestamp(value: str | None) -> datetime:
    if not value:
        raise ValueError("Missing timestamp")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def extract_session_id(path: Path) -> str:
    match = UUID_RE.search(path.name)
    if not match:
        raise ValueError(f"Could not parse session id from {path.name}")
    return match.group(1).lower()


def find_latest_task_started(path: Path) -> datetime | None:
    latest: datetime | None = None
    for obj in _iter_json_objects(path):
        payload = obj.get("payload") or {}
        if payload.get("type") != "task_started":
            continue
        latest = parse_timestamp(obj.get("timestamp"))
    return latest


def iter_token_events(
    path: Path,
    *,
    usage_field: str = "last_token_usage",
) -> Iterator[TokenEvent]:
    session_id = extract_session_id(path)

    for obj in _iter_json_objects(path):
        payload = obj.get("payload") or {}
        if payload.get("type") != "token_count":
            continue

        info = payload.get("info") or {}
        usage_payload = info.get(usage_field)
        if not usage_payload:
            continue

        yield TokenEvent(
            session_id=session_id,
            event_ts=parse_timestamp(obj.get("timestamp")),
            usage=TokenUsage.from_payload(usage_payload),
            source_path=path,
        )


def _iter_json_objects(path: Path) -> Iterator[dict]:
    with path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            try:
                yield json.loads(raw_line)
            except json.JSONDecodeError:
                continue
