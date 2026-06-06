from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from codex_token_menubar.models import TokenEvent, TokenUsage
from codex_token_menubar.queries import (
    get_cumulative_summary,
    get_period_summary,
    get_top_sessions,
)
from codex_token_menubar.store import init_db, insert_token_events, replace_daily_rollup, upsert_session


def test_today_query_uses_rolling_24_hours(tmp_path):
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)
    tz = ZoneInfo("Asia/Shanghai")
    insert_token_events(
        conn,
        [
            TokenEvent(
                "session-a",
                datetime(2026, 6, 4, 3, 59, tzinfo=UTC),
                TokenUsage(10, 2, 3, 15),
                tmp_path / "a.jsonl",
            ),
            TokenEvent(
                "session-a",
                datetime(2026, 6, 4, 4, 0, tzinfo=UTC),
                TokenUsage(20, 5, 7, 30),
                tmp_path / "a.jsonl",
            ),
            TokenEvent(
                "session-a",
                datetime(2026, 6, 5, 3, 30, tzinfo=UTC),
                TokenUsage(4, 1, 2, 8),
                tmp_path / "a.jsonl",
            ),
        ],
    )

    summary = get_period_summary(
        conn,
        "today",
        datetime(2026, 6, 5, 12, 0, tzinfo=tz),
        tz,
    )

    assert summary["total_tokens"] == 38
    assert summary["uncached_input_tokens"] == 18


def test_week_query_uses_rolling_7_days(tmp_path):
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)
    tz = ZoneInfo("Asia/Shanghai")
    insert_token_events(
        conn,
        [
            TokenEvent(
                "session-a",
                datetime(2026, 6, 3, 0, 59, tzinfo=UTC),
                TokenUsage(5, 1, 1, 5),
                tmp_path / "a.jsonl",
            ),
            TokenEvent(
                "session-a",
                datetime(2026, 6, 3, 1, 0, tzinfo=UTC),
                TokenUsage(7, 2, 3, 14),
                tmp_path / "a.jsonl",
            ),
            TokenEvent(
                "session-a",
                datetime(2026, 6, 9, 4, 0, tzinfo=UTC),
                TokenUsage(10, 4, 6, 20),
                tmp_path / "a.jsonl",
            ),
        ],
    )

    summary = get_period_summary(
        conn,
        "week",
        datetime(2026, 6, 10, 9, 0, tzinfo=tz),
        tz,
    )

    assert summary["total_tokens"] == 34
    assert summary["cached_input_tokens"] == 6


def test_month_query_uses_rolling_30_days(tmp_path):
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)
    tz = ZoneInfo("Asia/Shanghai")
    insert_token_events(
        conn,
        [
            TokenEvent(
                "session-a",
                datetime(2026, 5, 21, 9, 59, tzinfo=UTC),
                TokenUsage(8, 2, 2, 12),
                tmp_path / "a.jsonl",
            ),
            TokenEvent(
                "session-a",
                datetime(2026, 5, 21, 10, 0, tzinfo=UTC),
                TokenUsage(10, 5, 5, 25),
                tmp_path / "a.jsonl",
            ),
            TokenEvent(
                "session-a",
                datetime(2026, 6, 20, 9, 0, tzinfo=UTC),
                TokenUsage(4, 1, 2, 8),
                tmp_path / "a.jsonl",
            ),
        ],
    )

    summary = get_period_summary(
        conn,
        "month",
        datetime(2026, 6, 20, 18, 0, tzinfo=tz),
        tz,
    )

    assert summary["total_tokens"] == 33
    assert summary["input_tokens"] == 14


def test_cumulative_query_sums_all_rollups(tmp_path):
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)
    replace_daily_rollup(conn, date(2026, 6, 1), TokenUsage(10, 5, 5, 25))
    replace_daily_rollup(conn, date(2026, 6, 2), TokenUsage(4, 1, 2, 8))

    summary = get_cumulative_summary(conn)

    assert summary["total_tokens"] == 33
    assert summary["cache_hit_rate"] == 0.4286


def test_top_sessions_query_returns_sorted_rows(tmp_path):
    conn = sqlite3.connect(tmp_path / "usage.db")
    init_db(conn)
    session_a = "018f3b9a-7d1c-7b62-8a9d-1234567890ab"
    session_b = "018f3b9a-8e2d-7c73-9bad-abcdef123456"
    now = datetime(2026, 6, 5, 12, 0, tzinfo=UTC)
    upsert_session(conn, session_a, tmp_path / f"{session_a}.jsonl", now, now)
    upsert_session(conn, session_b, tmp_path / f"{session_b}.jsonl", now, now)
    insert_token_events(
        conn,
        [
            TokenEvent(session_a, datetime(2026, 6, 5, 9, 0, tzinfo=UTC), TokenUsage(10, 2, 3, 15), tmp_path / "a.jsonl"),
            TokenEvent(session_b, datetime(2026, 6, 5, 10, 0, tzinfo=UTC), TokenUsage(20, 5, 5, 30), tmp_path / "b.jsonl"),
        ],
    )

    top_sessions = get_top_sessions(
        conn,
        start=datetime(2026, 6, 5, 0, 0, tzinfo=UTC),
        end=datetime(2026, 6, 6, 0, 0, tzinfo=UTC),
        limit=5,
    )

    assert [row["session_id"] for row in top_sessions] == [session_b, session_a]
    assert top_sessions[0]["total_tokens"] == 30
