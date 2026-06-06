from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta


def today_bounds(now: datetime, tz) -> tuple[datetime, datetime]:
    end = now.astimezone(tz)
    return end - timedelta(hours=24), end


def week_bounds(now: datetime, tz) -> tuple[datetime, datetime]:
    end = now.astimezone(tz)
    return end - timedelta(days=7), end


def month_bounds(now: datetime, tz) -> tuple[datetime, datetime]:
    end = now.astimezone(tz)
    return end - timedelta(days=30), end


def get_period_summary(conn: sqlite3.Connection, period: str, now: datetime, tz) -> dict:
    if period == "today":
        start, end = today_bounds(now, tz)
    elif period == "week":
        start, end = week_bounds(now, tz)
    elif period == "month":
        start, end = month_bounds(now, tz)
    else:
        raise ValueError(f"Unsupported period: {period}")
    return _fetch_event_summary(conn, start, end)


def get_cumulative_summary(conn: sqlite3.Connection) -> dict:
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(total_tokens), 0),
            COALESCE(SUM(input_tokens), 0),
            COALESCE(SUM(cached_input_tokens), 0),
            COALESCE(SUM(uncached_input_tokens), 0),
            COALESCE(SUM(output_tokens), 0)
        FROM daily_rollups
        """
    ).fetchone()
    return _summary_dict(*row)


def get_top_sessions(
    conn: sqlite3.Connection,
    start: datetime,
    end: datetime,
    limit: int = 5,
) -> list[dict]:
    rows = conn.execute(
        """
        SELECT
            token_events.session_id,
            sessions.thread_name,
            SUM(token_events.total_tokens) AS total_tokens,
            SUM(token_events.input_tokens) AS input_tokens,
            SUM(token_events.cached_input_tokens) AS cached_input_tokens,
            SUM(token_events.uncached_input_tokens) AS uncached_input_tokens,
            SUM(token_events.output_tokens) AS output_tokens
        FROM token_events
        LEFT JOIN sessions ON sessions.session_id = token_events.session_id
        WHERE token_events.event_ts >= ? AND token_events.event_ts < ?
        GROUP BY token_events.session_id, sessions.thread_name
        ORDER BY total_tokens DESC, token_events.session_id ASC
        LIMIT ?
        """,
        (start.isoformat(), end.isoformat(), limit),
    ).fetchall()
    return [
        {
            "session_id": row[0],
            "thread_name": row[1],
            **_summary_dict(row[2], row[3], row[4], row[5], row[6]),
        }
        for row in rows
    ]


def _fetch_rollup_summary(conn: sqlite3.Connection, start: date, end: date) -> dict:
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(total_tokens), 0),
            COALESCE(SUM(input_tokens), 0),
            COALESCE(SUM(cached_input_tokens), 0),
            COALESCE(SUM(uncached_input_tokens), 0),
            COALESCE(SUM(output_tokens), 0)
        FROM daily_rollups
        WHERE period_date >= ? AND period_date <= ?
        """,
        (start.isoformat(), end.isoformat()),
    ).fetchone()
    return _summary_dict(*row)


def _fetch_event_summary(
    conn: sqlite3.Connection,
    start: datetime,
    end: datetime,
) -> dict:
    start_utc = start.astimezone(UTC).isoformat()
    end_utc = end.astimezone(UTC).isoformat()
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(total_tokens), 0),
            COALESCE(SUM(input_tokens), 0),
            COALESCE(SUM(cached_input_tokens), 0),
            COALESCE(SUM(uncached_input_tokens), 0),
            COALESCE(SUM(output_tokens), 0)
        FROM token_events
        WHERE event_ts >= ? AND event_ts <= ?
        """,
        (start_utc, end_utc),
    ).fetchone()
    return _summary_dict(*row)


def _summary_dict(
    total_tokens: int,
    input_tokens: int,
    cached_input_tokens: int,
    uncached_input_tokens: int,
    output_tokens: int,
) -> dict:
    hit_rate = round(cached_input_tokens / input_tokens, 4) if input_tokens else 0.0
    return {
        "total_tokens": total_tokens,
        "input_tokens": input_tokens,
        "cached_input_tokens": cached_input_tokens,
        "uncached_input_tokens": uncached_input_tokens,
        "output_tokens": output_tokens,
        "cache_hit_rate": hit_rate,
    }
