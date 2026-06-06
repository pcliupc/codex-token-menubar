from __future__ import annotations

import os
from pathlib import Path

from codex_token_menubar.config import APP_DIRNAME, DB_FILENAME, STATE_FILENAME


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", "~/.codex")).expanduser()


def app_dir() -> Path:
    return codex_home() / APP_DIRNAME


def database_path() -> Path:
    return app_dir() / DB_FILENAME


def state_path() -> Path:
    return app_dir() / STATE_FILENAME


def session_roots() -> list[Path]:
    base = codex_home()
    return [base / "sessions", base / "archived_sessions"]
