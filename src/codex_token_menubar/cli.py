from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import UTC, datetime

from codex_token_menubar.formatting import (
    format_percentage,
    format_refresh_timestamp,
    format_token_count,
)
from codex_token_menubar.indexer import refresh_all
from codex_token_menubar.paths import app_dir, codex_home, database_path
from codex_token_menubar.queries import get_cumulative_summary, get_period_summary
from codex_token_menubar.store import init_db


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    args = _build_parser().parse_args(argv)
    payload = _dispatch(args)
    _emit(payload, args.format)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="codex-token-menubar")
    subparsers = parser.add_subparsers(dest="command", required=True)

    refresh = subparsers.add_parser("refresh")
    refresh.add_argument("--format", choices=("json", "table"), default="table")

    summary = subparsers.add_parser("summary")
    summary.add_argument(
        "--period",
        choices=("today", "week", "month", "cumulative"),
        required=True,
    )
    summary.add_argument("--format", choices=("json", "table"), default="table")

    doctor = subparsers.add_parser("doctor")
    doctor.add_argument("--format", choices=("json", "table"), default="table")

    return parser


def _dispatch(args: argparse.Namespace) -> dict:
    conn = _connect_database()
    if args.command == "refresh":
        summary = refresh_all(conn)
        return {
            "files_scanned": summary.files_scanned,
            "events_inserted": summary.events_inserted,
            "rebuilt_files": summary.rebuilt_files,
            "touched_dates": sorted(day.isoformat() for day in summary.touched_dates),
            "database_path": str(database_path()),
        }
    if args.command == "summary":
        tz = datetime.now().astimezone().tzinfo or UTC
        if args.period == "cumulative":
            return get_cumulative_summary(conn)
        return get_period_summary(conn, args.period, datetime.now(tz), tz)
    if args.command == "doctor":
        last_refresh = conn.execute(
            "SELECT MAX(last_indexed_at) FROM file_checkpoints"
        ).fetchone()[0]
        indexed_session_count = conn.execute(
            "SELECT COUNT(*) FROM sessions"
        ).fetchone()[0]
        return {
            "codex_home": str(codex_home()),
            "codex_home_exists": codex_home().exists(),
            "database_path": str(database_path()),
            "database_exists": database_path().exists(),
            "indexed_session_count": indexed_session_count,
            "last_refresh_timestamp": last_refresh,
        }
    raise ValueError(f"Unsupported command: {args.command}")


def _connect_database() -> sqlite3.Connection:
    app_dir().mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(database_path())
    init_db(conn)
    return conn


def _emit(payload: dict, output_format: str) -> None:
    if output_format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    label_map = {
        "total_tokens": "总量",
        "input_tokens": "输入",
        "cached_input_tokens": "缓存",
        "uncached_input_tokens": "未缓存",
        "output_tokens": "输出",
        "cache_hit_rate": "命中率",
        "files_scanned": "扫描文件",
        "events_inserted": "新增事件",
        "rebuilt_files": "重建文件",
        "touched_dates": "更新日期",
        "database_path": "数据库",
        "codex_home": "Codex 目录",
        "codex_home_exists": "Codex 目录存在",
        "database_exists": "数据库存在",
        "indexed_session_count": "已索引会话数",
        "last_refresh_timestamp": "最近刷新",
    }
    for key, value in payload.items():
        display = value
        if key.endswith("_tokens") and isinstance(value, int):
            display = format_token_count(value)
        elif key == "cache_hit_rate":
            display = format_percentage(value)
        elif key == "last_refresh_timestamp":
            display = format_refresh_timestamp(value)
        print(f"{label_map.get(key, key)}: {display}")


if __name__ == "__main__":
    raise SystemExit(main())
