from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)


ROOT = Path(__file__).resolve().parents[1]
ICON_DIR = ROOT / "src" / "codex_token_menubar" / "assets" / "icons"
PNG_PATH = ICON_DIR / "app_icon.png"
ICO_PATH = ICON_DIR / "app_icon.ico"
ICNS_PATH = ICON_DIR / "app_icon.icns"


def main() -> int:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication.instance() or QGuiApplication([])
    image = render_icon(1024)
    image.save(str(PNG_PATH))
    image.save(str(ICO_PATH))
    build_icns(image)
    app.quit()
    return 0


def render_icon(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    inset = size * 0.08
    outer = QRectF(inset, inset, size - inset * 2, size - inset * 2)

    bg = QLinearGradient(outer.topLeft(), outer.bottomRight())
    bg.setColorAt(0.0, QColor("#25352f"))
    bg.setColorAt(1.0, QColor("#111915"))
    painter.setBrush(bg)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(outer, size * 0.22, size * 0.22)

    glow = QRadialGradient(outer.center(), outer.width() * 0.6)
    glow.setColorAt(0.0, QColor(104, 194, 140, 90))
    glow.setColorAt(1.0, QColor(104, 194, 140, 0))
    painter.setBrush(glow)
    painter.drawRoundedRect(outer.adjusted(size * 0.06, size * 0.06, -size * 0.06, -size * 0.06), size * 0.2, size * 0.2)

    gauge_rect = outer.adjusted(size * 0.18, size * 0.18, -size * 0.18, -size * 0.18)
    gauge_path = QPainterPath()
    gauge_path.arcMoveTo(gauge_rect, 212)
    gauge_path.arcTo(gauge_rect, 212, -244)

    base_pen = QPen(QColor("#d9d2c1"), size * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(base_pen)
    painter.drawPath(gauge_path)

    active_pen = QPen(QColor("#68c28c"), size * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(active_pen)
    active_path = QPainterPath()
    active_path.arcMoveTo(gauge_rect, 212)
    active_path.arcTo(gauge_rect, 212, -150)
    painter.drawPath(active_path)

    painter.setPen(Qt.PenStyle.NoPen)
    for x_factor, height_factor, color in (
        (0.38, 0.17, "#b8c8bd"),
        (0.5, 0.28, "#68c28c"),
        (0.62, 0.22, "#79d6bb"),
    ):
        bar = QRectF(
            outer.left() + outer.width() * x_factor,
            outer.top() + outer.height() * 0.52,
            outer.width() * 0.08,
            outer.height() * height_factor,
        )
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(bar, size * 0.025, size * 0.025)

    dot_center = QPointF(outer.center().x(), outer.bottom() - outer.height() * 0.16)
    painter.setBrush(QColor("#d9d2c1"))
    painter.drawEllipse(dot_center, size * 0.045, size * 0.045)

    painter.end()
    return image


def build_icns(image: QImage) -> None:
    iconutil = shutil.which("iconutil")
    if not iconutil:
        return

    iconset = ICON_DIR / "app_icon.iconset"
    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir(parents=True)

    size_map = {
        "icon_16x16.png": 16,
        "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32,
        "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128,
        "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256,
        "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512,
        "icon_512x512@2x.png": 1024,
    }
    for filename, px in size_map.items():
        scaled = image.scaled(px, px, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        scaled.save(str(iconset / filename))

    subprocess.run(
        [iconutil, "-c", "icns", str(iconset), "-o", str(ICNS_PATH)],
        check=True,
    )
    shutil.rmtree(iconset)


if __name__ == "__main__":
    raise SystemExit(main())
