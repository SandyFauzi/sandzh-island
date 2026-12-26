"""Colors, letters and shapes of the interface, after macOS and iOS in dark mode.

The same file lies in Sandzh Convert, so both programs look like one family.
Values and reasons: DESIGN.md.
"""

from __future__ import annotations

import ctypes
import math
import os
from functools import lru_cache
from pathlib import Path

from PyQt6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QFontMetricsF, QPainterPath
from PyQt6.QtWidgets import QLabel, QMenu, QPushButton


class Palette:
    """One theme. Text colors reach 4.5:1 on every surface they are used on."""

    def __init__(self, **colours: str):
        self.__dict__.update(colours)


DARK = Palette(
    ground="#000000",
    window="#121214",
    tile="#1c1c1e",
    control="#2c2c2e",
    hover="#3a3a3c",
    pressed="#48484a",
    thumb="#636366",
    line="#2e2e31",
    text="#ffffff",
    # 60 % and 55 % of Apple's label color on a tile.
    soft="#98989f",
    faint="#8b8b92",
    # White letters on Apple's own #0a84ff reach only 3.6:1.
    accent="#0b70e8",
    accent_hover="#1a7bee",
    # The accent as the color of letters on a dark surface.
    link="#5eaaff",
    green="#30d158",
    orange="#ff9f0a",
    red="#ff6961",
)

LIGHT = Palette(
    ground="#ffffff",
    window="#f2f2f7",
    tile="#ffffff",
    control="#e4e4e9",
    hover="#d9d9df",
    pressed="#cdcdd4",
    thumb="#ffffff",
    line="#e2e2e7",
    text="#1d1d1f",
    soft="#66666c",
    faint="#6a6a70",
    accent="#0b70e8",
    accent_hover="#0a66d4",
    link="#0660c9",
    green="#1d7f37",
    orange="#a85b00",
    red="#c9281f",
)


# ---------------------------------------------------------------------------
# Letters
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def font_family() -> str:
    """SF Pro when it is installed, otherwise the font of Windows."""
    families = set(QFontDatabase.families())
    if "SF Pro Display" not in families:
        # Fonts installed for one user are missing in Qt's own list.
        folder = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts"
        for file in folder.glob("SF*"):
            name = file.stem.lower().replace(" ", "").replace("-", "")
            if name.startswith(("sfprodisplay", "sfprotext")) and "italic" not in name:
                families.update(QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(file))))
    for wanted in ("SF Pro Display", "SF Pro Text", "Segoe UI Variable Text"):
        if wanted in families:
            return wanted
    return "Segoe UI"


@lru_cache(maxsize=64)
def font(size: float, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    """`size` in pixels. All digits get the same width, so numbers do not jump."""
    result = QFont(font_family())
    result.setPixelSize(round(size))
    result.setWeight(weight)
    # SF Pro Display is drawn for large sizes and is too tight in small ones.
    spacing = 0.22 if size < 14 else 0.08 if size < 20 else -0.2 if size < 40 else -1.0
    result.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    result.setFeature(QFont.Tag("tnum"), 1)
    result.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    # Gray edges as on a Mac, without the colored ones of Windows.
    result.setStyleStrategy(QFont.StyleStrategy.NoSubpixelAntialias)
    return result


MEDIUM = QFont.Weight.Medium
BOLD = QFont.Weight.Bold


def label(text: str = "", size: float = 13, colour: str = "", weight: QFont.Weight = QFont.Weight.Normal, wrap: bool = False) -> QLabel:
    result = QLabel(text)
    result.setTextFormat(Qt.TextFormat.PlainText)
    result.setFont(font(size, weight))
    result.setWordWrap(wrap)
    if colour:
        result.setStyleSheet(f"color: {colour};")
    return result


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

# Apple's corner bends slowly into the straight edge. Shares of the radius,
# measured from the corner: end point, then the two control points before it.
_REACH = 1.52866
_BENDS = (
    ((0.63149, 0.07491), (1.08849, 0.0), (0.86841, 0.0)),
    ((0.07491, 0.63149), (0.37282, 0.16906), (0.16906, 0.37282)),
    ((0.0, _REACH), (0.0, 0.86841), (0.0, 1.08849)),
)


def smooth_rect(rect: QRectF, radius: float) -> QPainterPath:
    """A rectangle with the continuous corners of iOS."""
    path = QPainterPath()
    if min(rect.width(), rect.height()) < 2 * _REACH * radius:
        # Too small for the long bend, for example a capsule.
        radius = min(radius, rect.width() / 2, rect.height() / 2)
        path.addRoundedRect(rect, radius, radius)
        return path

    left, top, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
    # Corner, direction along the first edge and along the second edge.
    corners = (
        ((left, top), (0, 1), (1, 0)),
        ((left, bottom), (1, 0), (0, -1)),
        ((right, bottom), (0, -1), (-1, 0)),
        ((right, top), (-1, 0), (0, 1)),
    )

    def point(corner, away, along, share) -> QPointF:
        x = corner[0] + radius * (share[0] * along[0] + share[1] * away[0])
        y = corner[1] + radius * (share[0] * along[1] + share[1] * away[1])
        return QPointF(x, y)

    for number, (corner, away, along) in enumerate(corners):
        begin = point(corner, away, along, (_REACH, 0.0))
        if number == 0:
            path.moveTo(begin)
        else:
            path.lineTo(begin)
        for end, first, second in _BENDS:
            path.cubicTo(point(corner, away, along, first), point(corner, away, along, second), point(corner, away, along, end))
    path.closeSubpath()
    return path


def neck(first: QPointF, radius: float, second: QPointF, other_radius: float, strength: float) -> QPainterPath:
    """The bridge between two drops that are parting. `strength` 1 is thick, 0 is torn."""
    path = QPainterPath()
    way = math.hypot(second.x() - first.x(), second.y() - first.y())
    if strength <= 0.05 or way <= abs(radius - other_radius) + 0.5:
        return path
    overlap = overlap_other = 0.0
    if way < radius + other_radius:
        overlap = math.acos((radius ** 2 + way ** 2 - other_radius ** 2) / (2 * radius * way))
        overlap_other = math.acos((other_radius ** 2 + way ** 2 - radius ** 2) / (2 * other_radius * way))
    direction = math.atan2(second.y() - first.y(), second.x() - first.x())
    tangent = math.acos((radius - other_radius) / way)
    share = 0.5 * min(1.0, strength)

    def at(center: QPointF, angle: float, length: float) -> QPointF:
        return QPointF(center.x() + length * math.cos(angle), center.y() + length * math.sin(angle))

    angles = (
        direction + overlap + (tangent - overlap) * share,
        direction - overlap - (tangent - overlap) * share,
        direction + math.pi - overlap_other - (math.pi - overlap_other - tangent) * share,
        direction - math.pi + overlap_other + (math.pi - overlap_other - tangent) * share,
    )
    upper, lower = at(first, angles[0], radius), at(first, angles[1], radius)
    upper_other, lower_other = at(second, angles[2], other_radius), at(second, angles[3], other_radius)
    bend = min(share * 2.4, math.hypot(upper.x() - upper_other.x(), upper.y() - upper_other.y()) / (radius + other_radius))
    bend *= min(1.0, way * 2 / (radius + other_radius))
    quarter = math.pi / 2
    path.moveTo(upper)
    path.cubicTo(at(upper, angles[0] - quarter, radius * bend), at(upper_other, angles[2] + quarter, other_radius * bend), upper_other)
    path.lineTo(lower_other)
    path.cubicTo(at(lower_other, angles[3] - quarter, other_radius * bend), at(lower, angles[1] + quarter, radius * bend), lower)
    path.closeSubpath()
    return path


def mixed(colour: str, alpha: float) -> QColor:
    result = QColor(colour)
    result.setAlphaF(alpha)
    return result


# ---------------------------------------------------------------------------
# Motion
# ---------------------------------------------------------------------------

def _spring(progress: float) -> float:
    """A spring that is just a little too soft: it passes the goal by 1.5 % once."""
    damping = 0.8
    speed = 9.0
    swing = speed * math.sqrt(1 - damping * damping)
    fade = math.exp(-damping * speed * progress)
    value = 1 - fade * (math.cos(swing * progress) + damping * speed / swing * math.sin(swing * progress))
    return 1.0 if progress >= 1 else value


@lru_cache(maxsize=1)
def spring() -> QEasingCurve:
    curve = QEasingCurve()
    curve.setCustomType(_spring)
    return curve


def later(action) -> None:
    """After Qt has finished with the current click."""
    QTimer.singleShot(0, action)


def moves() -> bool:
    """Whether Windows is set to show animations."""
    enabled = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
    return bool(enabled.value)


# ---------------------------------------------------------------------------
# Style of the plain Qt parts
# ---------------------------------------------------------------------------

def stylesheet(theme: Palette) -> str:
    return f"""
QWidget {{ color: {theme.text}; }}
QLabel {{ background: transparent; border: none; }}
QFrame#tile {{ background: {theme.tile}; border-radius: 16px; }}
QPushButton {{ background: {theme.control}; border: 2px solid transparent; border-radius: 15px; padding: 0 13px; min-height: 26px; }}
QPushButton:hover {{ background: {theme.hover}; }}
QPushButton:pressed {{ background: {theme.pressed}; }}
QPushButton:focus {{ border-color: {theme.link}; }}
QPushButton:disabled {{ color: {theme.faint}; background: {theme.tile}; }}
QPushButton#primary {{ background: {theme.accent}; color: #ffffff; border-radius: 19px; min-height: 34px; padding: 0 20px; }}
QPushButton#primary:hover {{ background: {theme.accent_hover}; }}
QPushButton#primary:focus {{ border-color: {theme.text}; }}
QPushButton#primary:disabled {{ background: {theme.control}; color: {theme.faint}; }}
QPushButton#link {{ background: transparent; color: {theme.link}; padding: 0 8px; border-radius: 8px; }}
QPushButton#link:hover {{ background: {theme.control}; }}
QPushButton#link:disabled {{ color: {theme.faint}; background: transparent; }}
QLineEdit {{ background: transparent; border: none; padding: 0; selection-background-color: {theme.accent}; selection-color: #ffffff; }}
QListWidget, QScrollArea, QWidget#inside {{ background: transparent; border: none; outline: none; }}
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 3px 1px 3px 1px; }}
QScrollBar::handle:vertical {{ background: {theme.pressed}; border-radius: 3px; min-height: 28px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 0; }}
QMenu {{ background: {theme.control}; border: 1px solid {theme.hover}; border-radius: 11px; padding: 5px; }}
QMenu::item {{ padding: 6px 26px 6px 24px; border-radius: 6px; }}
QMenu::item:selected {{ background: {theme.accent}; color: #ffffff; }}
QMenu::item:disabled {{ color: {theme.faint}; background: transparent; }}
QMenu::separator {{ height: 1px; background: {theme.hover}; margin: 5px 10px; }}
QToolTip {{ color: {theme.text}; background: {theme.control}; border: 1px solid {theme.hover}; padding: 4px 7px; }}
"""


def menu(parent) -> QMenu:
    """A menu with really round corners: Qt would leave black ones."""
    result = QMenu(parent)
    result.setWindowFlags(result.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
    result.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    result.setFont(font(13))
    return result


def button(text: str, action, kind: str = "") -> QPushButton:
    """`kind` is empty, "primary" or "link"."""
    result = QPushButton(text)
    result.setAccessibleName(text)
    # The ring around the focus is for the keyboard, a click does not need it.
    result.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    result.setFont(font(13, MEDIUM))
    if kind:
        result.setObjectName(kind)
    result.clicked.connect(lambda: action())
    return result
