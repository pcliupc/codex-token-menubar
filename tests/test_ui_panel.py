from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from PySide6.QtWidgets import QLabel, QPushButton

from codex_token_menubar.models import FileCheckpoint, TokenEvent, TokenUsage
from codex_token_menubar.store import (
    init_db,
    insert_token_events,
    replace_daily_rollup,
    upsert_file_checkpoint,
)
from codex_token_menubar.ui.panel import SummaryPanel


def test_summary_panel_renders_cards_and_fields(qtbot, tmp_path):
    db_path = tmp_path / "usage.db"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    tz = ZoneInfo("Asia/Shanghai")
    fixed_now = datetime(2026, 6, 5, 12, 0, tzinfo=tz)
    insert_token_events(
        conn,
        [
            TokenEvent(
                "session-a",
                datetime(2026, 6, 4, 4, 0, tzinfo=UTC),
                TokenUsage(10, 4, 6, 20),
                tmp_path / "a.jsonl",
            ),
            TokenEvent(
                "session-a",
                datetime(2026, 6, 2, 5, 0, tzinfo=UTC),
                TokenUsage(5, 2, 2, 10),
                tmp_path / "a.jsonl",
            ),
            TokenEvent(
                "session-a",
                datetime(2026, 5, 21, 10, 0, tzinfo=UTC),
                TokenUsage(3, 1, 1, 5),
                tmp_path / "a.jsonl",
            ),
        ],
    )
    replace_daily_rollup(conn, datetime(2026, 6, 3, 0, 0, tzinfo=UTC).date(), TokenUsage(5, 2, 2, 10))
    replace_daily_rollup(conn, datetime(2026, 6, 4, 0, 0, tzinfo=UTC).date(), TokenUsage(10, 4, 6, 20))
    replace_daily_rollup(conn, datetime(2026, 5, 21, 0, 0, tzinfo=UTC).date(), TokenUsage(3, 1, 1, 5))
    upsert_file_checkpoint(
        conn,
        FileCheckpoint(
            session_file=tmp_path / "session.jsonl",
            inode=1,
            mtime=1_717_584_000,
            size=100,
            last_offset=100,
            last_indexed_at=datetime(2026, 6, 5, 12, 30, tzinfo=UTC),
        ),
    )

    panel = SummaryPanel(
        db_path=db_path,
        now_provider=lambda: fixed_now,
        tz=tz,
    )
    qtbot.addWidget(panel)
    panel.refresh_data()

    label_texts = [label.text() for label in panel.findChildren(QLabel)]
    button_texts = [button.text() for button in panel.findChildren(QPushButton)]

    for title in ("24h", "7d", "30d", "累计"):
        assert title in label_texts
    for field_name in ("总量", "输入", "缓存", "未缓存", "输出", "命中率"):
        assert any(field_name in text for text in label_texts)
    assert any("最近刷新" in text for text in label_texts)
    assert "刷新" in button_texts
    assert "20" in label_texts
    assert "30" in label_texts
    assert "35" in label_texts


def test_summary_panel_refresh_triggers_data_refresh(qtbot, tmp_path):
    db_path = tmp_path / "usage.db"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    tz = ZoneInfo("Asia/Shanghai")
    fixed_now = datetime(2026, 6, 5, 12, 0, tzinfo=tz)
    refresh_calls: list[str] = []

    def refresher() -> None:
        refresh_calls.append("called")
        conn = sqlite3.connect(db_path)
        init_db(conn)
        insert_token_events(
            conn,
            [
                TokenEvent(
                    "session-a",
                    datetime(2026, 6, 5, 3, 0, tzinfo=UTC),
                    TokenUsage(10, 4, 6, 20),
                    tmp_path / "a.jsonl",
                )
            ],
        )
        replace_daily_rollup(conn, datetime(2026, 6, 5, 0, 0, tzinfo=UTC).date(), TokenUsage(10, 4, 6, 20))
        upsert_file_checkpoint(
            conn,
            FileCheckpoint(
                session_file=tmp_path / "session.jsonl",
                inode=1,
                mtime=1_717_584_000,
                size=100,
                last_offset=100,
                last_indexed_at=datetime(2026, 6, 5, 12, 30, tzinfo=UTC),
            ),
        )

    panel = SummaryPanel(
        db_path=db_path,
        now_provider=lambda: fixed_now,
        tz=tz,
        refresh_callback=refresher,
    )
    qtbot.addWidget(panel)

    panel.refresh_button.click()

    assert refresh_calls == ["called"]
    label_texts = [label.text() for label in panel.findChildren(QLabel)]
    assert "24h" in label_texts
    assert any(text == "20" for text in label_texts)
