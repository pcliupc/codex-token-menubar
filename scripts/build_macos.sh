#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-$ROOT_DIR/.venv/bin/python}"
ICON_PATH="$ROOT_DIR/src/codex_token_menubar/assets/icons/app_icon.icns"
BUILD_DIR="$ROOT_DIR/build/pyinstaller"
DIST_DIR="$ROOT_DIR/dist"
APP_NAME="Codex Token Usage.app"
ZIP_PATH="$DIST_DIR/codex-token-menubar-macos.zip"

if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "Python runtime not found at $PYTHON_BIN" >&2
  exit 1
fi

"$PYTHON_BIN" "$ROOT_DIR/scripts/generate_icons.py"
mkdir -p "$BUILD_DIR" "$DIST_DIR"

"$PYTHON_BIN" -m PyInstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name "Codex Token Usage" \
  --icon "$ICON_PATH" \
  --specpath "$BUILD_DIR" \
  --workpath "$BUILD_DIR/work" \
  --distpath "$DIST_DIR" \
  --paths "$ROOT_DIR/src" \
  --add-data "$ROOT_DIR/src/codex_token_menubar/assets:codex_token_menubar/assets" \
  "$ROOT_DIR/src/codex_token_menubar/ui/tray.py"

rm -f "$ZIP_PATH"
/usr/bin/ditto -c -k --keepParent --sequesterRsrc "$DIST_DIR/$APP_NAME" "$ZIP_PATH"
