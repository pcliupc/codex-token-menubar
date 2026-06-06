from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from codex_token_menubar.models import FileCheckpoint, TokenEvent, TokenUsage
from codex_token_menubar.parser import extract_session_id, iter_token_events
from codex_token_menubar.paths import session_roots
from codex_token_menubar.store import (
    init_db,
    insert_token_events,
    replace_daily_rollup,
    upsert_file_checkpoint,
    upsert_session,
)


LOCAL_TZ = datetime.now().astimezone().tzinfo or UTC


@dataclass(frozen=True, slots=True)
class IndexResult:
    path: Path
    session_id: str
    mode: str
    events_inserted: int
    touched_dates: set[date]


@dataclass(frozen=True, slots=True)
class RefreshSummary:
    files_scanned: int
    events_inserted: int
    rebuilt_files: int
    touched_dates: set[date]


def discover_session_files() -> list[Path]:
    sessions_dir, archived_dir = session_roots()
    paths: list[Path] = []
    if sessions_dir.exists():
        paths.extend(sorted(sessions_dir.rglob("*.jsonl")))
    if archived_dir.exists():
        paths.extend(sorted(archived_dir.glob("*.jsonl")))
    return paths


def stat_signature(path: Path) -> tuple[int | None, int, int]:
    stats = path.stat()
    inode = getattr(stats, "st_ino", None) or None
    return inode, stats.st_size, int(stats.st_mtime)


def index_path(path: Path, conn: sqlite3.Connection) -> IndexResult:
    session_id = extract_session_id(path)
    checkpoint = _get_checkpoint(conn, path)
    existing_session_path = _get_session_path(conn, session_id)

    if checkpoint is None and existing_session_path and existing_session_path != str(path):
        _drop_checkpoint(conn, Path(existing_session_path))
        result = _index_full(path, conn, session_id=session_id, mode="moved")
        _sync_session_paths(conn, session_id, path)
        return result

    if checkpoint is None:
        return _index_full(path, conn, session_id=session_id, mode="new")

    inode, size, mtime = stat_signature(path)
    changed_inode = checkpoint["inode"] is not None and inode is not None and inode != checkpoint["inode"]
    if size < checkpoint["size"] or changed_inode:
        return rebuild_path(path, conn)

    if size == checkpoint["size"] and mtime == checkpoint["mtime"]:
        return IndexResult(path=path, session_id=session_id, mode="unchanged", events_inserted=0, touched_dates=set())

    return _index_incremental(path, conn, session_id=session_id, checkpoint=checkpoint)


def rebuild_path(path: Path, conn: sqlite3.Connection) -> IndexResult:
    session_id = extract_session_id(path)
    old_dates = _session_dates(conn, session_id)
    with conn:
        conn.execute("DELETE FROM token_events WHERE session_id = ?", (session_id,))
    result = _index_full(path, conn, session_id=session_id, mode="rebuild")
    touched_dates = old_dates | result.touched_dates
    _recompute_daily_rollups(conn, touched_dates)
    return IndexResult(
        path=path,
        session_id=session_id,
        mode="rebuild",
        events_inserted=result.events_inserted,
        touched_dates=touched_dates,
    )


def refresh_all(conn: sqlite3.Connection) -> RefreshSummary:
    init_db(conn)
    scanned = 0
    inserted = 0
    rebuilt = 0
    touched_dates: set[date] = set()

    for path in discover_session_files():
        result = index_path(path, conn)
        scanned += 1
        inserted += result.events_inserted
        touched_dates |= result.touched_dates
        if result.mode == "rebuild":
            rebuilt += 1

    _cleanup_stale_checkpoints(conn)
    return RefreshSummary(
        files_scanned=scanned,
        events_inserted=inserted,
        rebuilt_files=rebuilt,
        touched_dates=touched_dates,
    )


def _index_full(path: Path, conn: sqlite3.Connection, *, session_id: str, mode: str) -> IndexResult:
    events = list(iter_token_events(path))
    inserted = insert_token_events(conn, events)
    _upsert_session_from_events(conn, session_id, path, events)
    _upsert_checkpoint(conn, path)
    touched_dates = {_event_local_date(event.event_ts) for event in events}
    if touched_dates:
        _recompute_daily_rollups(conn, touched_dates)
    return IndexResult(
        path=path,
        session_id=session_id,
        mode=mode,
        events_inserted=inserted,
        touched_dates=touched_dates,
    )


def _index_incremental(
    path: Path,
    conn: sqlite3.Connection,
    *,
    session_id: str,
    checkpoint: sqlite3.Row,
) -> IndexResult:
    events = list(_iter_token_events_from_offset(path, checkpoint["last_offset"]))
    inserted = insert_token_events(conn, events)
    _upsert_session_from_events(conn, session_id, path, events)
    _upsert_checkpoint(conn, path)
    touched_dates = {_event_local_date(event.event_ts) for event in events}
    if touched_dates:
        _recompute_daily_rollups(conn, touched_dates)
    return IndexResult(
        path=path,
        session_id=session_id,
        mode="incremental",
        events_inserted=inserted,
        touched_dates=touched_dates,
    )


def _iter_token_events_from_offset(path: Path, offset: int) -> list[TokenEvent]:
    session_id = extract_session_id(path)
    events: list[TokenEvent] = []
    with path.open("r", encoding="utf-8") as handle:
        handle.seek(offset)
        for raw_line in handle:
            try:
                obj = json.loads(raw_line)
            except json.JSONDecodeError:
                continue
            payload = obj.get("payload") or {}
            if payload.get("type") != "token_count":
                continue
            info = payload.get("info") or {}
            usage_payload = info.get("last_token_usage")
            if not usage_payload:
                continue
            events.append(
                TokenEvent(
                    session_id=session_id,
                    event_ts=datetime.fromisoformat(obj["timestamp"].replace("Z", "+00:00")),
                    usage=TokenUsage.from_payload(usage_payload),
                    source_path=path,
                )
            )
    return events


def _upsert_session_from_events(
    conn: sqlite3.Connection,
    session_id: str,
    path: Path,
    events: list[TokenEvent],
) -> None:
    if not events:
        return
    upsert_session(
        conn,
        session_id=session_id,
        session_file=path,
        first_seen_at=events[0].event_ts,
        last_seen_at=events[-1].event_ts,
    )


def _upsert_checkpoint(conn: sqlite3.Connection, path: Path) -> None:
    inode, size, mtime = stat_signature(path)
    upsert_file_checkpoint(
        conn,
        FileCheckpoint(
            session_file=path,
            inode=inode,
            mtime=mtime,
            size=size,
            last_offset=size,
            last_indexed_at=datetime.now(UTC),
        ),
    )


def _get_checkpoint(conn: sqlite3.Connection, path: Path) -> sqlite3.Row | None:
    conn.row_factory = sqlite3.Row
    return conn.execute(
        """
        SELECT session_file, session_id, inode, mtime, size, last_offset, last_indexed_at
        FROM file_checkpoints
        WHERE session_file = ?
        """,
        (str(path),),
    ).fetchone()


def _get_session_path(conn: sqlite3.Connection, session_id: str) -> str | None:
    row = conn.execute(
        "SELECT session_file FROM sessions WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    if row is None:
        return None
    if isinstance(row, sqlite3.Row):
        return row["session_file"]
    return row[0]


def _session_dates(conn: sqlite3.Connection, session_id: str) -> set[date]:
    rows = conn.execute(
        "SELECT event_ts FROM token_events WHERE session_id = ?",
        (session_id,),
    ).fetchall()
    dates: set[date] = set()
    for row in rows:
        raw = row["event_ts"] if isinstance(row, sqlite3.Row) else row[0]
        dates.add(_event_local_date(datetime.fromisoformat(raw)))
    return dates


def _event_local_date(event_ts: datetime) -> date:
    return event_ts.astimezone(LOCAL_TZ).date()


def _recompute_daily_rollups(conn: sqlite3.Connection, days: set[date]) -> None:
    for day in days:
        start_local = datetime.combine(day, time.min, tzinfo=LOCAL_TZ)
        end_local = start_local + timedelta(days=1)
        start_utc = start_local.astimezone(UTC).isoformat()
        end_utc = end_local.astimezone(UTC).isoformat()
        row = conn.execute(
            """
            SELECT
                COALESCE(SUM(input_tokens), 0),
                COALESCE(SUM(cached_input_tokens), 0),
                COALESCE(SUM(uncached_input_tokens), 0),
                COALESCE(SUM(output_tokens), 0),
                COALESCE(SUM(total_tokens), 0)
            FROM token_events
            WHERE event_ts >= ? AND event_ts < ?
            """,
            (start_utc, end_utc),
        ).fetchone()
        values = tuple(row) if not isinstance(row, sqlite3.Row) else tuple(row)
        usage = TokenUsage(
            input_tokens=values[0],
            cached_input_tokens=values[1],
            output_tokens=values[3],
            total_tokens=values[4],
        )
        if usage.total_tokens == 0:
            with conn:
                conn.execute(
                    "DELETE FROM daily_rollups WHERE period_date = ?",
                    (day.isoformat(),),
                )
            continue
        replace_daily_rollup(conn, day, usage)


def _sync_session_paths(conn: sqlite3.Connection, session_id: str, path: Path) -> None:
    with conn:
        conn.execute(
            "UPDATE sessions SET session_file = ? WHERE session_id = ?",
            (str(path), session_id),
        )
        conn.execute(
            "UPDATE token_events SET source_path = ? WHERE session_id = ?",
            (str(path), session_id),
        )


def _drop_checkpoint(conn: sqlite3.Connection, path: Path) -> None:
    with conn:
        conn.execute(
            "DELETE FROM file_checkpoints WHERE session_file = ?",
            (str(path),),
        )


def _cleanup_stale_checkpoints(conn: sqlite3.Connection) -> None:
    rows = conn.execute("SELECT session_file FROM file_checkpoints").fetchall()
    for row in rows:
        session_file = row["session_file"] if isinstance(row, sqlite3.Row) else row[0]
        if not os.path.exists(session_file):
            _drop_checkpoint(conn, Path(session_file))
