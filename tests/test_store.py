from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from codex_token_menubar.models import FileCheckpoint
from codex_token_menubar.paths import database_path
from codex_token_menubar.store import init_db, upsert_file_checkpoint, upsert_session


def test_database_path_is_under_codex_home(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / ".codex"))
    assert "token-usage" in str(database_path())


def test_store_initializes_required_tables(tmp_path):
    conn = sqlite3.connect(tmp_path / "usage.db")

    init_db(conn)

    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    assert {"sessions", "token_events", "daily_rollups", "file_checkpoints"} <= tables


def test_store_upserts_session_without_duplication(tmp_path):
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)

    first_seen = datetime(2026, 6, 5, 9, 0, tzinfo=UTC)
    last_seen = datetime(2026, 6, 5, 10, 0, tzinfo=UTC)
    updated_seen = datetime(2026, 6, 5, 11, 0, tzinfo=UTC)
    session_file = tmp_path / "session-a.jsonl"

    upsert_session(conn, "session-a", session_file, first_seen, last_seen)
    upsert_session(conn, "session-a", session_file, first_seen, updated_seen)

    row = conn.execute(
        "SELECT session_id, session_file, first_seen_at, last_seen_at FROM sessions"
    ).fetchone()
    assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
    assert row == (
        "session-a",
        str(session_file),
        "2026-06-05T09:00:00+00:00",
        "2026-06-05T11:00:00+00:00",
    )


def test_store_persists_file_checkpoint(tmp_path):
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)

    checkpoint = FileCheckpoint(
        session_file=tmp_path / "session-a.jsonl",
        inode=42,
        mtime=1_717_584_000,
        size=2048,
        last_offset=1024,
        last_indexed_at=datetime(2026, 6, 5, 12, 0, tzinfo=UTC),
    )

    upsert_file_checkpoint(conn, checkpoint)

    row = conn.execute(
        """
        SELECT session_file, inode, mtime, size, last_offset, last_indexed_at
        FROM file_checkpoints
        """
    ).fetchone()
    assert row == (
        str(checkpoint.session_file),
        42,
        1_717_584_000,
        2048,
        1024,
        "2026-06-05T12:00:00+00:00",
    )
