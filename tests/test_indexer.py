from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from codex_token_menubar.indexer import refresh_all
from codex_token_menubar.store import init_db


SESSION_ID = "018f3b9a-7d1c-7b62-8a9d-1234567890ab"


def test_indexer_processes_new_session_file(tmp_path, monkeypatch):
    codex_home = tmp_path / ".codex"
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    path = codex_home / "sessions" / "2026" / "06" / "05" / f"session-{SESSION_ID}.jsonl"
    _write_session(
        path,
        [
            _task_started("2026-06-05T09:00:00Z"),
            _token_count("2026-06-05T09:01:00Z", 10, 2, 3, 15),
            _token_count("2026-06-05T09:02:00Z", 7, 0, 2, 9),
        ],
    )
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)

    refresh_all(conn)

    assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM token_events").fetchone()[0] == 2
    assert conn.execute("SELECT total_tokens FROM daily_rollups").fetchone()[0] == 24


def test_indexer_resumes_from_last_offset(tmp_path, monkeypatch):
    codex_home = tmp_path / ".codex"
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    path = codex_home / "sessions" / "2026" / "06" / "05" / f"session-{SESSION_ID}.jsonl"
    _write_session(path, [_token_count("2026-06-05T09:01:00Z", 10, 2, 3, 15)])
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)

    refresh_all(conn)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(_token_count("2026-06-05T09:02:00Z", 7, 0, 2, 9) + "\n")

    refresh_all(conn)

    checkpoint = conn.execute(
        "SELECT last_offset FROM file_checkpoints WHERE session_file = ?",
        (str(path),),
    ).fetchone()
    assert conn.execute("SELECT COUNT(*) FROM token_events").fetchone()[0] == 2
    assert conn.execute("SELECT SUM(total_tokens) FROM token_events").fetchone()[0] == 24
    assert checkpoint[0] == path.stat().st_size


def test_indexer_rebuilds_when_file_is_truncated(tmp_path, monkeypatch):
    codex_home = tmp_path / ".codex"
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    path = codex_home / "sessions" / "2026" / "06" / "05" / f"session-{SESSION_ID}.jsonl"
    _write_session(
        path,
        [
            _token_count("2026-06-05T09:01:00Z", 10, 2, 3, 15),
            _token_count("2026-06-05T09:02:00Z", 7, 0, 2, 9),
        ],
    )
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)

    refresh_all(conn)
    _write_session(path, [_token_count("2026-06-05T09:03:00Z", 2, 0, 2, 4)])

    refresh_all(conn)

    assert conn.execute("SELECT COUNT(*) FROM token_events").fetchone()[0] == 1
    assert conn.execute("SELECT SUM(total_tokens) FROM token_events").fetchone()[0] == 4
    assert conn.execute("SELECT total_tokens FROM daily_rollups").fetchone()[0] == 4


def test_indexer_deduplicates_when_session_moves_to_archived(tmp_path, monkeypatch):
    codex_home = tmp_path / ".codex"
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    session_path = (
        codex_home / "sessions" / "2026" / "06" / "05" / f"session-{SESSION_ID}.jsonl"
    )
    archived_path = codex_home / "archived_sessions" / f"session-{SESSION_ID}.jsonl"
    _write_session(session_path, [_token_count("2026-06-05T09:01:00Z", 10, 2, 3, 15)])
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)

    refresh_all(conn)
    archived_path.parent.mkdir(parents=True, exist_ok=True)
    session_path.rename(archived_path)

    refresh_all(conn)

    assert conn.execute("SELECT COUNT(*) FROM token_events").fetchone()[0] == 1
    assert conn.execute(
        "SELECT session_file FROM sessions WHERE session_id = ?",
        (SESSION_ID,),
    ).fetchone()[0] == str(archived_path)


def _write_session(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _task_started(timestamp: str) -> str:
    return json.dumps({"timestamp": timestamp, "payload": {"type": "task_started"}})


def _token_count(
    timestamp: str,
    input_tokens: int,
    cached_input_tokens: int,
    output_tokens: int,
    total_tokens: int,
) -> str:
    return json.dumps(
        {
            "timestamp": timestamp,
            "payload": {
                "type": "token_count",
                "info": {
                    "last_token_usage": {
                        "input_tokens": input_tokens,
                        "cached_input_tokens": cached_input_tokens,
                        "output_tokens": output_tokens,
                        "total_tokens": total_tokens,
                    },
                    "total_token_usage": {
                        "input_tokens": input_tokens,
                        "cached_input_tokens": cached_input_tokens,
                        "output_tokens": output_tokens,
                        "total_tokens": total_tokens,
                    },
                },
            },
        }
    )
