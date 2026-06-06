from __future__ import annotations

import sys
import sqlite3

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from codex_token_menubar.assets import runtime_icon_path
from codex_token_menubar.indexer import refresh_all
from codex_token_menubar.paths import app_dir, database_path
from codex_token_menubar.store import init_db
from codex_token_menubar.ui.panel import SummaryPanel


class TrayApplication:
    def __init__(self) -> None:
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)

        self.panel = SummaryPanel(
            db_path=database_path(),
            refresh_callback=self._refresh_index,
        )
        self.panel.refresh_from_source()
        self.tray = QSystemTrayIcon(self._icon(), self.app)
        self.tray.setToolTip("Codex Token Usage")
        self.tray.setContextMenu(self._build_menu())
        self.tray.activated.connect(self._handle_activation)

    def run(self) -> int:
        self.tray.show()
        return self.app.exec()

    def _build_menu(self) -> QMenu:
        menu = QMenu()
        refresh_action = QAction("刷新", menu)
        refresh_action.triggered.connect(self.panel.refresh_from_source)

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
        self.panel.refresh_from_source()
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
        conn = sqlite3.connect(database_path())
        try:
            init_db(conn)
            refresh_all(conn)
        finally:
            conn.close()


def main() -> int:
    if sys.platform.startswith("darwin"):
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus, False)
    tray = TrayApplication()
    return tray.run()


if __name__ == "__main__":
    raise SystemExit(main())
