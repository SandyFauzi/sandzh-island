"""Draws app.ico and app-icon.png: a dark tile with the Island at its top.

    python draw_icon.py
"""

import io
import sys
from pathlib import Path

from PIL import Image
from PyQt6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter

import look

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def draw(side: int) -> Image.Image:
    image = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    unit = side / 32
    tile = QRectF(1 * unit, 1 * unit, 30 * unit, 30 * unit)
    painter.fillPath(look.smooth_rect(tile, 7 * unit), QColor("#3a3a3c"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#ffffff"))
    # On whole pixels, so the small sizes stay sharp.
    height = max(3, round(5 * unit))
    width = round(18 * unit)
    left = (side - width) // 2
    top = round(8 * unit)
    painter.drawRoundedRect(QRectF(left, top, width, height), height / 2, height / 2)
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return Image.open(io.BytesIO(bytes(buffer.data()))).convert("RGBA")


def main() -> None:
    app = QGuiApplication(sys.argv + ["-platform", "offscreen"])
    folder = Path(__file__).resolve().parent
    pictures = [draw(side) for side in SIZES]
    pictures[-1].save(folder / "app.ico", sizes=[(side, side) for side in SIZES], append_images=pictures[:-1])
    pictures[-1].save(folder / "app-icon.png")
    app.quit()


if __name__ == "__main__":
    main()
