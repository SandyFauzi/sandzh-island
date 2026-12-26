"""Drawn symbols in the manner of SF Symbols. All of them are original.

Every symbol lies in a field of 24 by 24, with lines 1.8 thick and round ends.
{c} becomes the color.
"""

from __future__ import annotations

from functools import lru_cache

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QSize
from PyQt6.QtGui import QIcon, QImageReader, QPixmap

_LINE = 'fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"'
_SOLID = 'fill="{c}" stroke="{c}" stroke-width="1.6" stroke-linejoin="round"'


def _line(path: str) -> str:
    return f'<path {_LINE} d="{path}"/>'


def _solid(path: str) -> str:
    return f'<path {_SOLID} d="{path}"/>'


_SYMBOLS = {
    # Pages
    "gauge": _line("M5.6 18.4a9 9 0 1 1 12.8 0") + _line("M12 13.2l3.7-4.4") + '<circle cx="12" cy="13.4" r="1.9" fill="{c}"/>',
    "music": _line("M9.2 17.3V6.4l10-2.2v10.9") + _line("M9.2 9.6l10-2.2")
             + '<ellipse cx="6.7" cy="17.4" rx="2.9" ry="2.4" fill="{c}"/><ellipse cx="16.7" cy="15.2" rx="2.9" ry="2.4" fill="{c}"/>',
    "timer": _line("M12 21a7.6 7.6 0 1 0 0-15.2A7.6 7.6 0 0 0 12 21z") + _line("M9.8 2.9h4.4") + _line("M12 13.4V9.6") + _line("M18.2 6.6l1.2 1.2"),
    "send": _line("M20.8 3.4L10.6 13.5") + _line("M20.8 3.4l-6.4 17.2-3.8-7.1-7.2-3.7z"),
    "convert": _line("M4.6 10.4a7.7 7.7 0 0 1 14-2.6") + _line("M19.2 3.8v4.4h-4.4") + _line("M19.4 13.6a7.7 7.7 0 0 1-14 2.6") + _line("M4.8 20.2v-4.4h4.4"),
    "tasks": _line("M4 6.3l1.5 1.5 2.6-3") + _line("M4 12.9l1.5 1.5 2.6-3") + _line("M11.8 6.4H20M11.8 13H20M11.8 19.4H20") + '<circle cx="6" cy="19.4" r="1.5" fill="{c}"/>',
    # Player
    "play": _solid("M7.5 5.2v13.6L18.6 12z"),
    "pause": '<rect x="6" y="4.6" width="4.4" height="14.8" rx="1.5" fill="{c}"/><rect x="13.6" y="4.6" width="4.4" height="14.8" rx="1.5" fill="{c}"/>',
    "next": _solid("M3.6 7v10l7.8-5z") + _solid("M12.4 7v10l7.8-5z"),
    "previous": _solid("M20.4 7v10l-7.8-5z") + _solid("M11.6 7v10l-7.8-5z"),
    "quiet": _solid("M5 9.6h2.8L12 6.2v11.6l-4.2-3.4H5z"),
    "loud": _solid("M3.4 9.6h2.8l4.2-3.4v11.6l-4.2-3.4H3.4z") + _line("M14 9.2a4 4 0 0 1 0 5.6") + _line("M16.8 6.8a7.4 7.4 0 0 1 0 10.4"),
    "wave": _line("M4 10.4v3.2M8 7.4v9.2M12 4.4v15.2M16 8.2v7.6M20 10.4v3.2"),
    # Actions
    "more": '<circle cx="5.6" cy="12" r="1.8" fill="{c}"/><circle cx="12" cy="12" r="1.8" fill="{c}"/><circle cx="18.4" cy="12" r="1.8" fill="{c}"/>',
    "pin": _line("M9 3.6h6l-.7 6 3.2 3.4H6.5L9.7 9.6z") + _line("M12 13v7.4"),
    "pinned": _solid("M9 3.6h6l-.7 6 3.2 3.4H6.5L9.7 9.6z") + _line("M12 13v7.4"),
    "close": _line("M7 7l10 10M17 7L7 17"),
    "plus": _line("M12 5v14M5 12h14"),
    "check": _line("M5.5 12.6l4.2 4.2 8.8-9.6"),
    "warning": _line("M12 4.2L21 19.4H3z") + _line("M12 10.2v4") + '<circle cx="12" cy="16.7" r="1" fill="{c}"/>',
    "folder": _line("M3.6 7.4c0-1.2.8-2 2-2h3.6l2 2.2h7.2c1.2 0 2 .8 2 2v7.2c0 1.2-.8 2-2 2H5.6c-1.2 0-2-.8-2-2z"),
    "download": _line("M12 4v10.4M7.8 10.4L12 14.6l4.2-4.2") + _line("M4.4 15.4v2.8c0 1 .7 1.6 1.6 1.6h12c.9 0 1.6-.6 1.6-1.6v-2.8"),
    "arrow-down": _line("M12 4.6v14.8M6.4 13.8l5.6 5.6 5.6-5.6"),
    "arrow-up": _line("M12 19.4V4.6M6.4 10.2L12 4.6l5.6 5.6"),
    "settings": _line("M4 7.4h9M18.6 7.4H20M4 16.6h1.4M11 16.6h9") + _line("M15.8 9.8a2.4 2.4 0 1 0 0-4.8 2.4 2.4 0 0 0 0 4.8zM8.2 19a2.4 2.4 0 1 0 0-4.8 2.4 2.4 0 0 0 0 4.8z"),
    "code": _line("M8.6 7.4L4 12l4.6 4.6M15.4 7.4L20 12l-4.6 4.6"),
    "updown": _line("M8.4 9.4L12 5.8l3.6 3.6M8.4 14.6l3.6 3.6 3.6-3.6"),
    "bolt": _solid("M13 3.8L6.4 13h4.4l-.8 7.2L16.8 11h-4.6z"),
    # Kinds of files
    "picture": _line("M5.4 4.6h13.2c1 0 1.8.8 1.8 1.8v11.2c0 1-.8 1.8-1.8 1.8H5.4c-1 0-1.8-.8-1.8-1.8V6.4c0-1 .8-1.8 1.8-1.8z") + _line("M4 16.4l4.8-4.6 4 3.8 2.6-2.4 4.8 4.2") + '<circle cx="15.6" cy="8.9" r="1.5" fill="{c}"/>',
    "video": _line("M5.2 6h8.4c1 0 1.8.8 1.8 1.8v8.4c0 1-.8 1.8-1.8 1.8H5.2c-1 0-1.8-.8-1.8-1.8V7.8c0-1 .8-1.8 1.8-1.8z") + _solid("M17.8 10.8l3-2v6.4l-3-2z"),
    "document": _line("M6.6 3.6h7L18.6 8.6v10c0 1-.8 1.8-1.8 1.8H6.6c-1 0-1.8-.8-1.8-1.8V5.4c0-1 .8-1.8 1.8-1.8z") + _line("M13.4 3.8v5h5") + _line("M8.2 12.8h7M8.2 16.4h4.6"),
    "slides": _line("M3.6 4.8h16.8M5 4.8v9.4c0 .8.6 1.4 1.4 1.4h11.2c.8 0 1.4-.6 1.4-1.4V4.8") + _line("M12 15.6v2M8.6 20.4l3.4-2.8 3.4 2.8"),
    "table": _line("M5.2 4.8h13.6c1 0 1.6.6 1.6 1.6v11.2c0 1-.6 1.6-1.6 1.6H5.2c-1 0-1.6-.6-1.6-1.6V6.4c0-1 .6-1.6 1.6-1.6z") + _line("M3.8 9.6h16.4M3.8 14.4h16.4M9.6 9.8v9.2"),
    "data": _line("M9 4.2c-2 0-2.8.8-2.8 2.4v2.6c0 1.6-.8 2.6-2.4 2.8 1.6.2 2.4 1.2 2.4 2.8v2.6c0 1.6.8 2.4 2.8 2.4M15 4.2c2 0 2.8.8 2.8 2.4v2.6c0 1.6.8 2.6 2.4 2.8-1.6.2-2.4 1.2-2.4 2.8v2.6c0 1.6-.8 2.4-2.8 2.4"),
    "subtitle": _line("M5.4 5.4h13.2c1 0 1.8.8 1.8 1.8v9.6c0 1-.8 1.8-1.8 1.8H5.4c-1 0-1.8-.8-1.8-1.8V7.2c0-1 .8-1.8 1.8-1.8z") + _line("M7.2 14.8h4M14 14.8h2.8M7.2 11.4h2M12 11.4h4.8"),
    "model": _line("M12 3.6l7.4 4.2v8.4L12 20.4l-7.4-4.2V7.8z") + _line("M4.8 8L12 12l7.2-4M12 12v8"),
    "archive": _line("M4.4 8.4h15.2v9.8c0 .8-.6 1.4-1.4 1.4H5.8c-.8 0-1.4-.6-1.4-1.4z") + _line("M3.6 4.6h16.8v3.8H3.6z") + _line("M9.8 12.4h4.4"),
    "font": _line("M3.4 18.2L8.2 6l4.8 12.2M5 14.2h6.4") + _line("M20.4 11.8v6.4") + _line("M17.6 18.4a3.1 3.1 0 1 0 0-6.2 3.1 3.1 0 0 0 0 6.2z"),
}
# Kinds of files that share a symbol.
_SYMBOLS["sound"] = _SYMBOLS["wave"]
_SYMBOLS["pdf"] = _SYMBOLS["document"]
_SYMBOLS["text"] = _SYMBOLS["document"]
_SYMBOLS["other"] = _SYMBOLS["document"]


@lru_cache(maxsize=256)
def pixmap(name: str, colour: str, side: int, ratio: float = 1.0) -> QPixmap:
    markup = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{_SYMBOLS[name].replace("{c}", colour)}</svg>'
    data = QByteArray(markup.encode("utf-8"))
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, b"svg")
    pixels = max(1, round(side * ratio))
    reader.setScaledSize(QSize(pixels, pixels))
    result = QPixmap.fromImage(reader.read())
    result.setDevicePixelRatio(ratio)
    return result


def icon(name: str, colour: str, side: int = 24) -> QIcon:
    """Sharp on screens with 100 % and with 200 %."""
    result = QIcon(pixmap(name, colour, side, 1.0))
    result.addPixmap(pixmap(name, colour, side, 2.0))
    return result
