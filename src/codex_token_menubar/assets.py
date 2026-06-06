from __future__ import annotations

import sys
from pathlib import Path


def _package_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "codex_token_menubar"
    return Path(__file__).resolve().parent


def icon_dir() -> Path:
    return _package_root() / "assets" / "icons"


def runtime_icon_path() -> Path:
    return icon_dir() / "app_icon.png"


def macos_icon_path() -> Path:
    return icon_dir() / "app_icon.icns"


def windows_icon_path() -> Path:
    return icon_dir() / "app_icon.ico"
