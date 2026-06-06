from __future__ import annotations

import sys
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from codex_token_menubar.assets import runtime_icon_path
from codex_token_menubar.formatting import format_token_count
from codex_token_menubar.indexer import refresh_all
from codex_token_menubar.paths import app_dir, database_path
from codex_token_menubar.queries import get_period_summary
from codex_token_menubar.store import init_db
from codex_token_menubar.ui.panel import SummaryPanel


class TrayApplication:
    def __init__(
        self,
        *,
        db_path: Path | None = None,
        now_provider: Callable[[], datetime] | None = None,
        tz=None,
        refresh_index_callback: Callable[[], None] | None = None,
    ) -> None:
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)
        self._db_path = Path(db_path) if db_path is not None else database_path()
        self._now_provider = now_provider or (lambda: datetime.now().astimezone())
        self._tz = tz or datetime.now().astimezone().tzinfo or UTC
        self._refresh_index_callback = refresh_index_callback

        self.panel = SummaryPanel(
            db_path=self._db_path,
            now_provider=self._now_provider,
            tz=self._tz,
            refresh_callback=self._refresh_index,
        )
        self.panel.refresh_from_source()
        self.tray = QSystemTrayIcon(self._icon(), self.app)
        self.tray.setContextMenu(self._build_menu())
        self.tray.activated.connect(self._handle_activation)
        self._update_today_tooltip()

    def run(self) -> int:
        self.tray.show()
        return self.app.exec()

    def _build_menu(self) -> QMenu:
        menu = QMenu()
        refresh_action = QAction("刷新", menu)
        refresh_action.triggered.connect(self._refresh_panel_and_tooltip)

        open_data_dir = QAction("打开数据目录", menu)
        open_data_dir.triggered.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(app_dir())))
        )

        quit_action = QAction("退出", menu)
        quit_action.triggered.connect(self.app.quit)

        menu.addAction(refresh_action)
        menu.addAction(open_data_dir)
        menu.addSeparator()
        menu.addAction(quit_action)
        return menu

    def _handle_activation(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason not in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            return
        self._refresh_panel_and_tooltip()
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def _icon(self) -> QIcon:
        if runtime_icon_path().exists():
            icon = QIcon(str(runtime_icon_path()))
            if not icon.isNull():
                return icon
        return self.app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)

    def _refresh_index(self) -> None:
        app_dir().mkdir(parents=True, exist_ok=True)
        if self._refresh_index_callback is not None:
            self._refresh_index_callback()
            return
        conn = sqlite3.connect(self._db_path)
        try:
            init_db(conn)
            refresh_all(conn)
        finally:
            conn.close()

    def _refresh_panel_and_tooltip(self) -> None:
        self.panel.refresh_from_source()
        self._update_today_tooltip()

    def _update_today_tooltip(self) -> None:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        try:
            init_db(conn)
            summary = get_period_summary(conn, "today", self._now_provider(), self._tz)
        finally:
            conn.close()
        self.tray.setToolTip(f"今天累计: {format_token_count(summary['total_tokens'])}")


def main() -> int:
    if sys.platform.startswith("darwin"):
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus, False)
    tray = TrayApplication()
    return tray.run()


if __name__ == "__main__":
    raise SystemExit(main())
