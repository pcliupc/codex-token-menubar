from __future__ import annotations

from pathlib import Path

from codex_token_menubar.assets import (
    macos_icon_path,
    runtime_icon_path,
    windows_icon_path,
)


def test_icon_assets_exist_for_runtime_and_packaging():
    assert runtime_icon_path().suffix == ".png"
    assert runtime_icon_path().exists()
    assert macos_icon_path().suffix == ".icns"
    assert macos_icon_path().exists()
    assert windows_icon_path().suffix == ".ico"
    assert windows_icon_path().exists()


def test_build_scripts_reference_custom_icons():
    root = Path(__file__).resolve().parents[1]
    macos_script = (root / "scripts" / "build_macos.sh").read_text(encoding="utf-8")
    windows_script = (root / "scripts" / "build_windows.ps1").read_text(encoding="utf-8")

    assert "--icon" in macos_script
    assert "app_icon.icns" in macos_script
    assert "codex-token-menubar-macos.zip" in macos_script
    assert "ditto" in macos_script
    assert "--icon" in windows_script
    assert "app_icon.ico" in windows_script
