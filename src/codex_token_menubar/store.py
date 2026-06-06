from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Iterable

from codex_token_menubar.models import FileCheckpoint, TokenEvent, TokenUsage


def init_db(conn: sqlite3.Connection) -> None:
    with conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                session_file TEXT NOT NULL,
                thread_name TEXT,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS token_events (
                session_id TEXT NOT NULL,
                event_ts TEXT NOT NULL,
                source_path TEXT NOT NULL,
                input_tokens INTEGER NOT NULL,
                cached_input_tokens INTEGER NOT NULL,
                uncached_input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                total_tokens INTEGER NOT NULL,
                UNIQUE(session_id, event_ts)
            );

            CREATE TABLE IF NOT EXISTS daily_rollups (
                period_date TEXT PRIMARY KEY,
                input_tokens INTEGER NOT NULL,
                cached_input_tokens INTEGER NOT NULL,
                uncached_input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                total_tokens INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS file_checkpoints (
                session_file TEXT PRIMARY KEY,
                session_id TEXT,
                inode INTEGER,
                mtime INTEGER NOT NULL,
                size INTEGER NOT NULL,
                last_offset INTEGER NOT NULL,
                last_indexed_at TEXT NOT NULL
            );
            """
        )


def upsert_session(
    conn: sqlite3.Connection,
    session_id: str,
    session_file: Path,
    first_seen_at: datetime,
    last_seen_at: datetime,
) -> None:
    with conn:
        conn.execute(
            """
            INSERT INTO sessions (session_id, session_file, first_seen_at, last_seen_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                session_file = excluded.session_file,
                first_seen_at = MIN(sessions.first_seen_at, excluded.first_seen_at),
                last_seen_at = MAX(sessions.last_seen_at, excluded.last_seen_at)
            """,
            (
                session_id,
                str(session_file),
                first_seen_at.isoformat(),
                last_seen_at.isoformat(),
            ),
        )


def insert_token_events(conn: sqlite3.Connection, events: Iterable[TokenEvent]) -> int:
    rows = [
        (
            event.session_id,
            event.event_ts.isoformat(),
            str(event.source_path),
            event.usage.input_tokens,
            event.usage.cached_input_tokens,
            event.usage.uncached_input_tokens,
            event.usage.output_tokens,
            event.usage.total_tokens,
        )
        for event in events
    ]
    if not rows:
        return 0

    with conn:
        before = conn.total_changes
        conn.executemany(
            """
            INSERT INTO token_events (
                session_id,
                event_ts,
                source_path,
                input_tokens,
                cached_input_tokens,
                uncached_input_tokens,
                output_tokens,
                total_tokens
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, event_ts) DO NOTHING
            """,
            rows,
        )
        return conn.total_changes - before


def upsert_file_checkpoint(conn: sqlite3.Connection, checkpoint: FileCheckpoint) -> None:
    session_id = _extract_session_id_from_path(checkpoint.session_file)
    with conn:
        conn.execute(
            """
            INSERT INTO file_checkpoints (
                session_file,
                session_id,
                inode,
                mtime,
                size,
                last_offset,
                last_indexed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_file) DO UPDATE SET
                session_id = excluded.session_id,
                inode = excluded.inode,
                mtime = excluded.mtime,
                size = excluded.size,
                last_offset = excluded.last_offset,
                last_indexed_at = excluded.last_indexed_at
            """,
            (
                str(checkpoint.session_file),
                session_id,
                checkpoint.inode,
                checkpoint.mtime,
                checkpoint.size,
                checkpoint.last_offset,
                checkpoint.last_indexed_at.isoformat(),
            ),
        )


def replace_daily_rollup(
    conn: sqlite3.Connection,
    period_date: date,
    usage: TokenUsage,
) -> None:
    with conn:
        conn.execute(
            """
            INSERT INTO daily_rollups (
                period_date,
                input_tokens,
                cached_input_tokens,
                uncached_input_tokens,
                output_tokens,
                total_tokens
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(period_date) DO UPDATE SET
                input_tokens = excluded.input_tokens,
                cached_input_tokens = excluded.cached_input_tokens,
                uncached_input_tokens = excluded.uncached_input_tokens,
                output_tokens = excluded.output_tokens,
                total_tokens = excluded.total_tokens
            """,
            (
                period_date.isoformat(),
                usage.input_tokens,
                usage.cached_input_tokens,
                usage.uncached_input_tokens,
                usage.output_tokens,
                usage.total_tokens,
            ),
        )


def _extract_session_id_from_path(path: Path) -> str | None:
    filename = path.name
    if filename.endswith(".jsonl"):
        parts = filename[:-6].rsplit("-", 5)
        if len(parts) == 6:
            return "-".join(parts[-5:]).lower()
    return None
