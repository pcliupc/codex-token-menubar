from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QSystemTrayIcon

from codex_token_menubar.models import FileCheckpoint, TokenEvent, TokenUsage
from codex_token_menubar.store import init_db, insert_token_events, replace_daily_rollup, upsert_file_checkpoint
from codex_token_menubar.ui.tray import TrayApplication


def _seed_today_usage(db_path, tmp_path) -> None:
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
    conn.close()


def test_tray_sets_today_total_tooltip_on_startup(tmp_path):
    db_path = tmp_path / "usage.db"
    tz = ZoneInfo("Asia/Shanghai")
    _seed_today_usage(db_path, tmp_path)

    tray_app = TrayApplication(
        db_path=db_path,
        now_provider=lambda: datetime(2026, 6, 5, 12, 0, tzinfo=tz),
        tz=tz,
        refresh_index_callback=lambda: None,
    )

    assert tray_app.tray.toolTip() == "今天累计: 20"


def test_tray_sets_zero_tooltip_when_database_is_empty(tmp_path):
    db_path = tmp_path / "usage.db"
    tz = ZoneInfo("Asia/Shanghai")

    tray_app = TrayApplication(
        db_path=db_path,
        now_provider=lambda: datetime(2026, 6, 5, 12, 0, tzinfo=tz),
        tz=tz,
        refresh_index_callback=lambda: None,
    )

    assert tray_app.tray.toolTip() == "今天累计: 0"


def test_refresh_menu_action_updates_tooltip_after_refresh(qtbot, tmp_path):
    db_path = tmp_path / "usage.db"
    tz = ZoneInfo("Asia/Shanghai")
    refresh_calls: list[str] = []

    def refresher() -> None:
        refresh_calls.append("called")
        _seed_today_usage(db_path, tmp_path)

    tray_app = TrayApplication(
        db_path=db_path,
        now_provider=lambda: datetime(2026, 6, 5, 12, 0, tzinfo=tz),
        tz=tz,
        refresh_index_callback=refresher,
    )
    refresh_calls.clear()

    refresh_action = next(
        action
        for action in tray_app.tray.contextMenu().actions()
        if isinstance(action, QAction) and action.text() == "刷新"
    )

    qtbot.wait(0)
    refresh_action.trigger()

    assert refresh_calls == ["called"]
    assert tray_app.tray.toolTip() == "今天累计: 20"


def test_activation_refreshes_tooltip_before_showing_panel(tmp_path, monkeypatch):
    db_path = tmp_path / "usage.db"
    tz = ZoneInfo("Asia/Shanghai")
    tray_app = TrayApplication(
        db_path=db_path,
        now_provider=lambda: datetime(2026, 6, 5, 12, 0, tzinfo=tz),
        tz=tz,
        refresh_index_callback=lambda: None,
    )

    observed_tooltips: list[str] = []
    monkeypatch.setattr(
        tray_app.panel,
        "show",
        lambda: observed_tooltips.append(tray_app.tray.toolTip()),
    )
    monkeypatch.setattr(tray_app.panel, "raise_", lambda: None)
    monkeypatch.setattr(tray_app.panel, "activateWindow", lambda: None)

    _seed_today_usage(db_path, tmp_path)
    tray_app._handle_activation(QSystemTrayIcon.ActivationReason.Trigger)

    assert observed_tooltips == ["今天累计: 20"]
    assert tray_app.tray.toolTip() == "今天累计: 20"
