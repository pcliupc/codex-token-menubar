from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from codex_token_menubar.formatting import (
    format_percentage,
    format_refresh_timestamp,
    format_token_count,
)
from codex_token_menubar.paths import database_path
from codex_token_menubar.queries import get_cumulative_summary, get_period_summary
from codex_token_menubar.store import init_db


class SummaryCard(QFrame):
    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setObjectName("summary-card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        self.title_label = QLabel(title, self)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.title_label.setObjectName("summary-card-title")
        self.total_label = QLabel("--", self)
        self.total_label.setObjectName("summary-card-total")
        self.total_caption = QLabel("总量", self)
        self.total_caption.setObjectName("summary-card-caption")
        self.detail_label = QLabel(self)
        self.detail_label.setWordWrap(True)
        self.detail_label.setObjectName("summary-card-detail")
        layout.addWidget(self.title_label)
        layout.addWidget(self.total_label)
        layout.addWidget(self.total_caption)
        layout.addWidget(self.detail_label)
        layout.addStretch()

    def set_summary(self, summary: dict) -> None:
        detail = "\n".join(
            [
                f"输入  {format_token_count(summary['input_tokens'])}",
                f"缓存  {format_token_count(summary['cached_input_tokens'])}",
                f"未缓存  {format_token_count(summary['uncached_input_tokens'])}",
                f"输出  {format_token_count(summary['output_tokens'])}",
                f"命中率  {format_percentage(summary['cache_hit_rate'])}",
            ]
        )
        self.total_label.setText(format_token_count(summary["total_tokens"]))
        self.detail_label.setText(detail)


class SummaryPanel(QWidget):
    def __init__(
        self,
        *,
        db_path: Path | None = None,
        now_provider=None,
        tz=None,
        refresh_callback: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._db_path = Path(db_path) if db_path is not None else database_path()
        self._now_provider = now_provider or (lambda: datetime.now().astimezone())
        self._tz = tz or datetime.now().astimezone().tzinfo or UTC
        self._refresh_callback = refresh_callback

        self.setWindowTitle("Codex Token Usage")
        self.resize(560, 380)
        self.setObjectName("summary-panel")
        self.setStyleSheet(
            """
            QWidget#summary-panel {
                background: #f4f1e8;
            }
            QFrame#summary-card {
                background: rgba(255, 255, 255, 0.92);
                border: 1px solid #ddd3c0;
                border-radius: 18px;
            }
            QLabel {
                color: #2f2923;
            }
            QLabel#summary-card-title {
                font-size: 15px;
                font-weight: 700;
                color: #635445;
            }
            QLabel#summary-card-total {
                font-size: 28px;
                font-weight: 800;
                color: #1f2a1f;
            }
            QLabel#summary-card-caption {
                font-size: 12px;
                color: #817468;
            }
            QLabel#summary-card-detail {
                font-size: 14px;
                line-height: 1.45;
                color: #3d3329;
            }
            QPushButton {
                background: #2d6a4f;
                color: white;
                border: 0;
                border-radius: 12px;
                padding: 10px 18px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: #23553f;
            }
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(16)
        header = QHBoxLayout()
        header.setSpacing(12)
        title_stack = QVBoxLayout()
        title_stack.setSpacing(4)
        self.header_title = QLabel("Codex Token Usage", self)
        self.header_title.setStyleSheet("font-size: 24px; font-weight: 800;")
        self.last_refresh_label = QLabel("最近刷新: --", self)
        self.last_refresh_label.setStyleSheet("font-size: 13px; color: #6f6257;")
        title_stack.addWidget(self.header_title)
        title_stack.addWidget(self.last_refresh_label)
        self.refresh_button = QPushButton("刷新", self)
        self.refresh_button.clicked.connect(self.refresh_from_source)
        header.addLayout(title_stack)
        header.addStretch()
        header.addWidget(self.refresh_button)
        root.addLayout(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        self.cards = {
            "24h": SummaryCard("24h", self),
            "7d": SummaryCard("7d", self),
            "30d": SummaryCard("30d", self),
            "累计": SummaryCard("累计", self),
        }
        positions = [("24h", 0, 0), ("7d", 0, 1), ("30d", 1, 0), ("累计", 1, 1)]
        for name, row, column in positions:
            grid.addWidget(self.cards[name], row, column)
        root.addLayout(grid)

        self.refresh_data()

    def refresh_data(self) -> None:
        summaries = self._load_summaries()
        for label, summary in summaries.items():
            self.cards[label].set_summary(summary)
        self.last_refresh_label.setText(f"最近刷新: {self._load_last_refresh_label()}")

    def refresh_from_source(self) -> None:
        if self._refresh_callback is not None:
            self._refresh_callback()
        self.refresh_data()

    def _load_summaries(self) -> dict[str, dict]:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        try:
            init_db(conn)
            now = self._now_provider()
            return {
                "24h": get_period_summary(conn, "today", now, self._tz),
                "7d": get_period_summary(conn, "week", now, self._tz),
                "30d": get_period_summary(conn, "month", now, self._tz),
                "累计": get_cumulative_summary(conn),
            }
        finally:
            conn.close()

    def _load_last_refresh_label(self) -> str:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        try:
            init_db(conn)
            value = conn.execute(
                "SELECT MAX(last_indexed_at) FROM file_checkpoints"
            ).fetchone()[0]
            return format_refresh_timestamp(value)
        finally:
            conn.close()
