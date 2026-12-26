"""The controls of the panel, drawn after macOS and iOS in dark mode."""

from __future__ import annotations

from functools import lru_cache
from typing import Callable, List, Optional, Sequence, Tuple

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRect, QRectF, QSize, Qt, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QImageReader, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QHBoxLayout, QLabel, QLayout, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

import icons
import look
from look import DARK as theme
from motion import Motion

_TOP = 90 * 16


def painter_for(widget: QWidget) -> QPainter:
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    return painter


def draw_focus(painter: QPainter, area: QRectF, radius: float) -> None:
    """The ring that shows where the keyboard is."""
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(theme.link), 2))
    painter.drawPath(look.smooth_rect(area.adjusted(1, 1, -1, -1), max(1.0, radius - 1)))


class Glide(QVariantAnimation):
    """Moves a number to a new goal and calls `on_value` on the way."""

    def __init__(self, parent: QWidget, on_value: Callable[[float], None], duration: int, curve=None):
        super().__init__(parent)
        self._duration = duration
        self.setEasingCurve(curve or look.QEasingCurve(look.QEasingCurve.Type.OutCubic))
        self.valueChanged.connect(on_value)

    def go(self, start: float, goal: float) -> None:
        self.stop()
        self.setDuration(self._duration if look.moves() else 0)
        self.setStartValue(float(start))
        self.setEndValue(float(goal))
        self.start()


# ---------------------------------------------------------------------------
# Surfaces and text
# ---------------------------------------------------------------------------

class Tile(QWidget):
    """A quiet surface that groups things that belong together."""

    def __init__(self, padding: Tuple[int, int, int, int] = (14, 12, 14, 12), radius: int = 18):
        super().__init__()
        self._radius = radius
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(*padding)
        self.box.setSpacing(0)

    def paintEvent(self, _event) -> None:
        painter_for(self).fillPath(look.smooth_rect(QRectF(self.rect()), self._radius), QColor(theme.tile))


class Hairline(QWidget):
    def __init__(self, indent: int = 0):
        super().__init__()
        self._indent = indent
        self.setFixedHeight(1)

    def paintEvent(self, _event) -> None:
        QPainter(self).fillRect(self._indent, 0, self.width() - self._indent, 1, QColor(theme.line))


class Elided(QLabel):
    """Keeps a long text on one line."""

    def __init__(self, text: str = "", size: float = 13, colour: str = theme.text, weight=look.QFont.Weight.Normal,
                 cut: Qt.TextElideMode = Qt.TextElideMode.ElideRight):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setFont(look.font(size, weight))
        self.setStyleSheet(f"color: {colour};")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        # Letters of other scripts are taller and would move everything below.
        self.setFixedHeight(round(size * 1.36))
        self._cut = cut
        self.full_text = None
        self.setText(text)

    def setText(self, text: str) -> None:
        if text == self.full_text:
            return
        self.full_text = text
        self.setToolTip(text)
        self.setAccessibleName(text)
        self._fit()

    def _fit(self) -> None:
        super().setText(self.fontMetrics().elidedText(self.full_text, self._cut, self.contentsRect().width()))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()


class Symbol(QLabel):
    def __init__(self, name: str, colour: str = theme.text, side: int = 20):
        super().__init__()
        self._side = side
        self.setFixedSize(side, side)
        self.show_symbol(name, colour)

    def show_symbol(self, name: str, colour: str = theme.text) -> None:
        self.setPixmap(icons.pixmap(name, colour, self._side, 2.0))


class Flow(QLayout):
    """Places widgets side by side and starts a new line when the width is used up."""

    def __init__(self, gap: int = 7):
        super().__init__()
        self._items: List = []
        self._gap = gap

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._place(QRect(0, 0, width, 0), move=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        return QSize(max((item.sizeHint().width() for item in self._items), default=0), 30)

    def setGeometry(self, area: QRect) -> None:
        super().setGeometry(area)
        self._place(area, move=True)

    def _place(self, area: QRect, move: bool) -> int:
        x = area.x()
        y = area.y()
        line = 0
        for item in self._items:
            size = item.sizeHint()
            if x > area.x() and x + size.width() > area.right() + 1:
                x = area.x()
                y += line + self._gap
                line = 0
            if move:
                item.setGeometry(QRect(x, y, size.width(), size.height()))
            x += size.width() + self._gap
            line = max(line, size.height())
        return y + line - area.y()


# ---------------------------------------------------------------------------
# Buttons
# ---------------------------------------------------------------------------

class Pressable(QAbstractButton):
    """Base of the drawn buttons: knows hover, press and keyboard focus."""

    def __init__(self, title: str, action: Optional[Callable[[], None]] = None):
        super().__init__()
        self.setAccessibleName(title)
        self.setToolTip(title)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self._motion = Motion(self, self.update)
        self._motion.add("size", 1.0, 0.30, 0.55, 0.002)
        self.pressed.connect(lambda: self._motion.go("size", 0.90, 0.16, 0.9))
        self.released.connect(lambda: self._motion.go("size", 1.0, 0.34, 0.45))
        if action is not None:
            self.clicked.connect(lambda: action())

    def mousePressEvent(self, event) -> None:
        # The ring belongs to the keyboard, so a click takes it away.
        ringed = QApplication.focusWidget()
        if isinstance(ringed, QAbstractButton):
            ringed.clearFocus()
        super().mousePressEvent(event)

    def begin(self) -> QPainter:
        """The button gives way under the finger and springs back."""
        painter = painter_for(self)
        size = self._motion["size"]
        if size != 1.0:
            painter.translate(self.width() / 2, self.height() / 2)
            painter.scale(size, size)
            painter.translate(-self.width() / 2, -self.height() / 2)
        return painter

    def ground(self, rest: Optional[str]) -> Optional[QColor]:
        """The color of the surface in the present state."""
        if self.isDown():
            return QColor(theme.pressed)
        if self.underMouse() and self.isEnabled():
            return QColor(theme.hover)
        return QColor(rest) if rest else None


class RoundButton(Pressable):
    """A symbol on a circle that appears under the pointer."""

    def __init__(self, name: str, title: str, action, side: int = 28, symbol_side: int = 16, rest: Optional[str] = None):
        super().__init__(title, action)
        self.symbol = name
        self.colour = theme.text
        self._symbol_side = symbol_side
        self._rest = rest
        self.setFixedSize(side, side)

    def show_symbol(self, name: str, title: str = "") -> None:
        if name == self.symbol:
            return
        self.symbol = name
        if title:
            self.setAccessibleName(title)
            self.setToolTip(title)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = self.begin()
        ground = self.ground(self._rest)
        if ground is not None:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ground)
            painter.drawEllipse(QRectF(self.rect()))
        inset = (self.width() - self._symbol_side) / 2
        area = QRectF(inset, inset, self._symbol_side, self._symbol_side)
        picture = icons.pixmap(self.symbol, self.colour if self.isEnabled() else theme.faint, self._symbol_side, 2.0)
        painter.drawPixmap(area, picture, QRectF(picture.rect()))
        if self.hasFocus():
            draw_focus(painter, QRectF(self.rect()), self.width() / 2)


class WordButton(Pressable):
    """A large circle with a word, as in the timer of the iPhone."""

    def __init__(self, title: str, colour: str, action, side: int = 76):
        super().__init__(title, action)
        self.colour = colour
        self.setFixedSize(side, side)

    def say(self, title: str, colour: str) -> None:
        if (title, colour) == (self.accessibleName(), self.colour):
            return
        self.colour = colour
        self.setAccessibleName(title)
        self.setToolTip(title)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = self.begin()
        strength = 0.34 if self.isDown() else 0.27 if self.underMouse() else 0.20
        area = QRectF(self.rect())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(look.mixed(self.colour, strength if self.isEnabled() else 0.10))
        painter.drawEllipse(area)
        painter.setPen(QColor(self.colour if self.isEnabled() else theme.faint))
        painter.setFont(look.font(14, look.MEDIUM))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, self.accessibleName())
        if self.hasFocus():
            draw_focus(painter, area, self.width() / 2)


class PushButton(Pressable):
    """A capsule with a word. The main one of a page is blue."""

    def __init__(self, title: str, action, is_main: bool = False):
        super().__init__(title, action)
        self.setToolTip("")
        self._is_main = is_main
        self.setText(title)

    def setText(self, text: str) -> None:
        super().setText(text)
        self.setAccessibleName(text)
        width = look.QFontMetrics(look.font(13, look.MEDIUM)).horizontalAdvance(text)
        self.setFixedSize(width + (44 if self._is_main else 28), 38 if self._is_main else 30)

    def paintEvent(self, _event) -> None:
        painter = self.begin()
        area = QRectF(self.rect())
        half = self.height() / 2
        if not self.isEnabled():
            ground = QColor(theme.control)
        elif self._is_main:
            ground = QColor(theme.accent_hover if self.underMouse() else theme.accent)
        else:
            ground = self.ground(theme.control)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ground)
        painter.drawRoundedRect(area, half, half)
        painter.setPen(QColor(theme.text if self.isEnabled() else theme.faint))
        painter.setFont(look.font(13, look.MEDIUM))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, self.text())
        if self.hasFocus():
            draw_focus(painter, area, half)


class Shortcut(Pressable):
    """A tile with a symbol and a word, as in the control center."""

    def __init__(self, name: str, title: str, action):
        super().__init__(title, action)
        self._symbol = name
        self.title = title
        self.setFixedHeight(46)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def say(self, title: str) -> None:
        self.title = title
        self.setAccessibleName(title)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = self.begin()
        area = QRectF(self.rect())
        painter.fillPath(look.smooth_rect(area, 15), self.ground(theme.tile))
        painter.drawPixmap(QPointF(13, 14), icons.pixmap(self._symbol, theme.soft, 18, 2.0))
        painter.setFont(look.font(13, look.MEDIUM))
        painter.setPen(QColor(theme.text))
        room = area.adjusted(38, 0, -8, 0)
        text = painter.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, int(room.width()))
        painter.drawText(room, Qt.AlignmentFlag.AlignVCenter, text)
        if self.hasFocus():
            draw_focus(painter, area, 15)


class Chip(Pressable):
    """One of several choices. The chosen one is white."""

    def __init__(self, title: str, note: str):
        super().__init__(title)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setToolTip(note)
        self.setAccessibleDescription(note)
        self._size = QSize(look.QFontMetrics(look.font(13, look.MEDIUM)).horizontalAdvance(title) + 26, 30)

    def sizeHint(self) -> QSize:
        return self._size

    def paintEvent(self, _event) -> None:
        painter = self.begin()
        area = QRectF(self.rect())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.text) if self.isChecked() else self.ground(theme.control))
        painter.drawRoundedRect(area, 15, 15)
        painter.setFont(look.font(13, look.MEDIUM))
        painter.setPen(QColor(theme.ground if self.isChecked() else theme.text))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, self.accessibleName())
        if self.hasFocus():
            draw_focus(painter, area, 15)


class RoundCheck(Pressable):
    """The circle in front of a reminder."""

    def __init__(self, title: str, checked: bool):
        super().__init__(title)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(24, 24)

    def paintEvent(self, _event) -> None:
        painter = self.begin()
        area = QRectF(self.rect()).adjusted(2.5, 2.5, -2.5, -2.5)
        if self.isChecked():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.accent))
            painter.drawEllipse(area)
            painter.drawPixmap(QPointF(5, 5), icons.pixmap("check", "#ffffff", 14, 2.0))
        else:
            painter.setPen(QPen(QColor(theme.soft if self.underMouse() else theme.thumb), 1.6))
            painter.drawEllipse(area)
        if self.hasFocus():
            draw_focus(painter, QRectF(self.rect()), 12)


class Segments(QWidget):
    """One choice out of a few, with a thumb that slides to it."""

    changed = pyqtSignal(int)

    def __init__(self, title: str, choices: Sequence[Tuple[int, str]], value: int):
        super().__init__()
        self.setFixedHeight(32)
        self.setAccessibleName(title)
        self._values = [choice[0] for choice in choices]
        row = QHBoxLayout(self)
        row.setContentsMargins(2, 2, 2, 2)
        row.setSpacing(0)
        self.group = QButtonGroup(self)
        for number, (amount, text) in enumerate(choices):
            part = _Segment(text, f"{title}: {text}")
            part.setChecked(amount == value)
            self.group.addButton(part, number)
            row.addWidget(part, 1)
        self.group.idClicked.connect(self._choose)
        self._place = float(self._values.index(value))
        self._glide = Glide(self, self._move, 260, look.spring())

    def value(self) -> int:
        return self._values[self.group.checkedId()]

    def _choose(self, number: int) -> None:
        self._glide.go(self._place, number)
        self.changed.emit(self._values[number])

    def _move(self, place: float) -> None:
        self._place = place
        self.update()

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        area = QRectF(self.rect())
        painter.fillPath(look.smooth_rect(area, 9), QColor(theme.tile))
        width = (area.width() - 4) / len(self._values)
        thumb = QRectF(2 + self._place * width, 2, width, area.height() - 4)
        painter.fillPath(look.smooth_rect(thumb, 7.5), QColor(theme.thumb if self.isEnabled() else theme.control))


class _Segment(Pressable):
    def __init__(self, text: str, title: str):
        super().__init__(title)
        self._text = text
        self.setCheckable(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, _event) -> None:
        painter = self.begin()
        painter.setFont(look.font(13, look.MEDIUM))
        is_plain = self.isChecked() or self.underMouse()
        painter.setPen(QColor(theme.faint if not self.isEnabled() else theme.text if is_plain else theme.soft))
        painter.drawText(QRectF(self.rect()), Qt.AlignmentFlag.AlignCenter, self._text)
        if self.hasFocus():
            draw_focus(painter, QRectF(self.rect()), 7.5)


class TabBar(QWidget):
    """The pages at the bottom, as on the iPhone: a symbol above a small word."""

    HEIGHT = 58
    chosen = pyqtSignal(int)

    def __init__(self, pages: Sequence[Tuple[str, str]]):
        super().__init__()
        self.setFixedHeight(self.HEIGHT)
        self.setAccessibleName("Pages")
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 2, 14, 8)
        row.setSpacing(0)
        self.group = QButtonGroup(self)
        for number, (symbol, text) in enumerate(pages):
            part = _Tab(symbol, text)
            self.group.addButton(part, number)
            row.addWidget(part, 1)
        self.group.button(0).setChecked(True)
        self.group.idClicked.connect(self.chosen.emit)

    def select(self, number: int) -> None:
        self.group.button(number).setChecked(True)


class _Tab(Pressable):
    def __init__(self, symbol: str, text: str):
        super().__init__(text)
        self._symbol = symbol
        self._text = text
        self.setToolTip("")
        self.setCheckable(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._motion.add("jump", 1.0, 0.36, 0.42, 0.002)
        self.toggled.connect(self._jump)

    def _jump(self, is_chosen: bool) -> None:
        if is_chosen:
            self._motion.push("jump", 5.5)

    def paintEvent(self, _event) -> None:
        painter = self.begin()
        colour = theme.link if self.isChecked() else theme.text if self.underMouse() else theme.soft
        side = 23 * max(0.6, min(1.24, self._motion["jump"]))
        picture = icons.pixmap(self._symbol, colour, 28, 2.0)
        place = QRectF((self.width() - side) / 2, 15.5 - side / 2, side, side)
        painter.drawPixmap(place, picture, QRectF(picture.rect()))
        painter.setFont(look.font(11, look.MEDIUM))
        painter.setPen(QColor(colour))
        painter.drawText(QRectF(0, 28, self.width(), 16), Qt.AlignmentFlag.AlignCenter, self._text)
        if self.hasFocus():
            draw_focus(painter, QRectF(self.rect()), 10)


# ---------------------------------------------------------------------------
# Measures
# ---------------------------------------------------------------------------

class Ring(QWidget):
    """A share of 0 to 100 as a ring, with a text in the middle."""

    def __init__(self, title: str, side: int, thickness: float, text_size: float, colour: str = theme.text):
        super().__init__()
        self.setFixedSize(side, side)
        self.setAccessibleName(title)
        self.colour = colour
        self._thickness = thickness
        self._text_size = text_size
        self._weight = look.MEDIUM if text_size < 30 else look.QFont.Weight.Normal
        self.value: Optional[float] = None
        self.text = "–"
        self.below = ""
        self._shown = 0.0
        self._goal = 0.0
        self._glide = Glide(self, self._move, 620)
        self._words = Rolling(self)

    def empty(self) -> None:
        """The next value fills the ring from the beginning."""
        self._glide.stop()
        self._shown = 0.0

    def show_value(self, value: Optional[float], text: str, below: str = "") -> None:
        if (value, text, below) == (self.value, self.text, self.below):
            return
        goal = max(0.0, min(100.0, value or 0.0))
        self._goal = goal
        self.value = value
        self.text = text
        self.below = below
        self.setAccessibleDescription(f"{text} {below}".strip())
        is_running = self._glide.state() == QVariantAnimation.State.Running
        if self.isVisible() and (is_running or abs(goal - self._shown) > 1.5):
            self._glide.go(self._shown, goal)
        elif self.isVisible():
            self._shown = goal
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._shown != self._goal:
            self._glide.go(self._shown, self._goal)

    def _move(self, value: float) -> None:
        self._shown = value
        self.update()

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        half = self._thickness / 2 + 0.5
        area = QRectF(self.rect()).adjusted(half, half, -half, -half)
        painter.setPen(QPen(QColor(theme.hover), self._thickness))
        painter.drawEllipse(area)
        if self._shown > 0:
            painter.setPen(QPen(QColor(self.colour), self._thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(area, _TOP, round(-360 * 16 * self._shown / 100))
        painter.setPen(QColor(theme.text if self.value is not None else theme.soft))
        painter.setFont(look.font(self._text_size, self._weight))
        middle = QRectF(self.rect())
        if self.below:
            middle.translate(0, -self._text_size * 0.16)
        self._words.draw(painter, middle, self.text)
        if self.below:
            painter.setPen(QColor(theme.soft))
            painter.setFont(look.font(13))
            painter.drawText(middle.translated(0, self._text_size * 0.86), Qt.AlignmentFlag.AlignCenter, self.below)


class Rolling:
    """Draws a number. Digits that change roll in from below."""

    def __init__(self, owner: QWidget):
        self._text: Optional[str] = None
        self._before = ""
        self._motion = Motion(owner, owner.update)
        self._motion.add("roll", 1.0, 0.36, 0.86, 0.004)

    def _follow(self, text: str) -> None:
        if text == self._text:
            return
        if self._text is not None and len(self._text) == len(text):
            self._before = self._text
            self._motion.springs["roll"].jump(0.0)
            self._motion.go("roll", 1.0)
        else:
            self._before = text
        self._text = text

    def draw(self, painter: QPainter, area: QRectF, text: str, align=Qt.AlignmentFlag.AlignCenter) -> None:
        """With the letters and the pen of `painter`."""
        self._follow(text)
        roll = self._motion["roll"]
        if roll >= 0.999 or self._before == text:
            painter.drawText(area, align | Qt.AlignmentFlag.AlignVCenter, text)
            return
        metrics = look.QFontMetricsF(painter.font())
        width = metrics.horizontalAdvance(text)
        x = area.x()
        if align & Qt.AlignmentFlag.AlignHCenter:
            x += (area.width() - width) / 2
        elif align & Qt.AlignmentFlag.AlignRight:
            x += area.width() - width
        way = metrics.height() * 0.42
        opacity = painter.opacity()
        for number, letter in enumerate(text):
            place = QRectF(x + metrics.horizontalAdvance(text[:number]), area.y(), metrics.horizontalAdvance(letter) + 4, area.height())
            old = self._before[number]
            if old == letter:
                painter.drawText(place, Qt.AlignmentFlag.AlignVCenter, letter)
                continue
            painter.setOpacity(opacity * max(0.0, 1 - 1.8 * roll))
            painter.drawText(place.translated(0, -way * roll), Qt.AlignmentFlag.AlignVCenter, old)
            painter.setOpacity(opacity * max(0.0, min(1.0, 1.6 * roll - 0.4)))
            painter.drawText(place.translated(0, way * (1 - roll)), Qt.AlignmentFlag.AlignVCenter, letter)
            painter.setOpacity(opacity)


class RollingLabel(QWidget):
    """A large number on its own, for example the clock."""

    def __init__(self, size: float, height: int, weight=look.MEDIUM):
        super().__init__()
        self._font = look.font(size, weight)
        self._words = Rolling(self)
        self.text = ""
        self.setFixedHeight(height)

    def setText(self, text: str) -> None:
        if text != self.text:
            self.text = text
            self.setAccessibleName(text)
            self.update()

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        painter.setFont(self._font)
        painter.setPen(QColor(theme.text))
        self._words.draw(painter, QRectF(self.rect()), self.text, Qt.AlignmentFlag.AlignLeft)


class Battery(QWidget):
    """The battery of the iPhone status bar, with its number inside."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(41, 19)
        self.setAccessibleName("Battery")
        self._charge = 0
        self._plugged = False

    def show_charge(self, charge: float, plugged: bool) -> None:
        if (round(charge), plugged) == (self._charge, self._plugged):
            return
        self._charge = round(charge)
        self._plugged = plugged
        self.setAccessibleDescription(f"{self._charge} percent")
        self.update()

    def paintEvent(self, _event) -> None:
        draw_battery(painter_for(self), self._charge, self._charge, self._plugged)


def draw_battery(painter: QPainter, charge: int, filled: float, plugged: bool) -> None:
    """At the origin, 41 x 19. `filled` may run ahead of or behind the number."""
    body = QRectF(0, 0, 37, 19)
    colour = theme.green if plugged else theme.red if charge <= 20 else theme.text
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(theme.pressed))
    painter.drawRoundedRect(body, 6, 6)
    painter.drawRoundedRect(QRectF(38.4, 6.5, 2.4, 6), 1.2, 1.2)
    shape = QPainterPath()
    shape.addRoundedRect(body, 6, 6)
    full = QRectF(0, 0, 37 * max(0.0, min(100.0, filled)) / 100, 19)
    empty = QRectF(full.right(), 0, 37 - full.width(), 19)
    painter.setFont(look.font(12.4, look.BOLD))
    # The number is dark on the filled part and white on the rest.
    for part, ground, ink in ((full, colour, theme.ground), (empty, None, theme.text)):
        painter.save()
        painter.setClipPath(shape)
        painter.setClipRect(part, Qt.ClipOperation.IntersectClip)
        if ground:
            painter.fillRect(part, QColor(ground))
        painter.setPen(QColor(ink))
        painter.drawText(body, Qt.AlignmentFlag.AlignCenter, str(charge))
        painter.restore()


class Bar(QWidget):
    """A thin line that fills, for the place in a song or the progress of a job."""

    def __init__(self, title: str, colour: str = theme.text, height: int = 5):
        super().__init__()
        self.setAccessibleName(title)
        self.setFixedHeight(height)
        self._colour = colour
        self.share = 0.0

    def set_colour(self, colour: str) -> None:
        self._colour = colour
        self.update()

    def set_share(self, share: float) -> None:
        self.share = max(0.0, min(1.0, share))
        self.setAccessibleDescription(f"{round(self.share * 100)} percent")
        self.update()

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        painter.setPen(Qt.PenStyle.NoPen)
        half = self.height() / 2
        painter.setBrush(QColor(theme.hover))
        painter.drawRoundedRect(QRectF(self.rect()), half, half)
        if self.share > 0:
            painter.setBrush(QColor(self._colour))
            painter.drawRoundedRect(QRectF(0, 0, max(self.height(), self.width() * self.share), self.height()), half, half)


class ThickSlider(QSlider):
    """The volume of the iPhone: no knob, the bar itself is moved."""

    def __init__(self, title: str):
        super().__init__(Qt.Orientation.Horizontal)
        self.setRange(0, 100)
        self.setAccessibleName(title)
        self.setFixedHeight(24)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def _set_from(self, x: float) -> None:
        self.setValue(round(100 * max(0.0, min(1.0, x / max(1, self.width())))))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self._set_from(event.position().x())

    def mouseMoveEvent(self, event) -> None:
        if self.isSliderDown():
            self._set_from(event.position().x())

    def mouseReleaseEvent(self, _event) -> None:
        self.setSliderDown(False)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        height = 11 if self.isSliderDown() or (self.underMouse() and self.isEnabled()) else 8
        area = QRectF(0, (self.height() - height) / 2, self.width(), height)
        shape = QPainterPath()
        shape.addRoundedRect(area, height / 2, height / 2)
        painter.fillPath(shape, QColor(theme.hover))
        painter.setClipPath(shape)
        filled = QRectF(area.x(), area.y(), area.width() * self.value() / 100, height)
        painter.fillRect(filled, QColor(theme.text if self.isEnabled() else theme.pressed))
        painter.setClipping(False)
        if self.hasFocus():
            draw_focus(painter, QRectF(self.rect()), 8)


# ---------------------------------------------------------------------------
# Pictures
# ---------------------------------------------------------------------------

def album_cover(encoded: Optional[str], side: int, ratio: float) -> Optional[QPixmap]:
    """The picture that a player sends, cut to a square with smooth corners."""
    if not encoded or len(encoded) > 700_000:
        return None
    buffer = QBuffer()
    buffer.setData(QByteArray.fromBase64(encoded.encode("ascii")))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 4096 ** 2:
        return None
    pixels = max(1, round(side * ratio))
    reader.setScaledSize(size.scaled(QSize(pixels, pixels), Qt.AspectRatioMode.KeepAspectRatioByExpanding))
    picture = reader.read()
    if picture.isNull():
        return None
    result = QPixmap(pixels, pixels)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipPath(look.smooth_rect(QRectF(0, 0, pixels, pixels), pixels * 0.16))
    painter.drawImage((pixels - picture.width()) // 2, (pixels - picture.height()) // 2, picture)
    painter.end()
    result.setDevicePixelRatio(ratio)
    return result


@lru_cache(maxsize=4)
def empty_cover(side: int, ratio: float) -> QPixmap:
    pixels = round(side * ratio)
    result = QPixmap(pixels, pixels)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillPath(look.smooth_rect(QRectF(0, 0, pixels, pixels), pixels * 0.16), QColor(theme.control))
    inside = round(pixels * 0.44)
    place = (pixels - inside) // 2
    painter.drawPixmap(place, place, icons.pixmap("music", theme.soft, inside))
    painter.end()
    result.setDevicePixelRatio(ratio)
    return result


def tint_of(picture: Optional[QPixmap]) -> str:
    """The strongest color of a cover, light enough for a black ground."""
    if picture is None:
        return theme.text
    small = picture.toImage().scaled(12, 12, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    best = QColor(theme.text)
    best_score = 0.0
    for x in range(1, 11):
        for y in range(1, 11):
            colour = small.pixelColor(x, y)
            score = colour.hsvSaturationF() * (0.35 + colour.valueF())
            if score > best_score:
                best_score = score
                best = colour
    if best_score < 0.18:
        return theme.text
    hue, saturation, _, _ = best.getHsvF()
    return QColor.fromHsvF(max(0.0, hue), min(0.62, saturation), 1.0).name()


class Cover(QWidget):
    """The cover is large while the music plays and steps back when it stops."""

    def __init__(self, side: int):
        super().__init__()
        self.setFixedSize(side, side)
        self._picture = empty_cover(side, 2.0)
        self._before: Optional[QPixmap] = None
        self._motion = Motion(self, self.update, self._forget)
        self._motion.add("size", 0.86, 0.5, 0.58, 0.002)
        self._motion.add("fade", 1.0, 0.4, 1.0, 0.004)

    def show_picture(self, picture: QPixmap) -> None:
        if picture is self._picture:
            return
        self._before = self._picture
        self._picture = picture
        self._motion.springs["fade"].jump(0.0)
        self._motion.go("fade", 1.0)
        self._motion.push("size", 1.6)

    def show_playing(self, is_playing: bool) -> None:
        goal = 1.0 if is_playing else 0.86
        if self._motion.springs["size"].goal != goal:
            self._motion.go("size", goal)

    def _forget(self) -> None:
        self._before = None

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        side = self.width() * min(1.0, self._motion["size"])
        inset = (self.width() - side) / 2
        place = QRectF(inset, inset, side, side)
        if self._before is not None:
            painter.drawPixmap(place, self._before, QRectF(self._before.rect()))
            painter.setOpacity(max(0.0, min(1.0, self._motion["fade"])))
        painter.drawPixmap(place, self._picture, QRectF(self._picture.rect()))


@lru_cache(maxsize=48)
def _shadow(radius: int) -> QPixmap:
    """The shadow of a small shape. `Shadow` stretches it to any size."""
    side = 2 * (Shadow.REACH + radius * 2) + 8
    result = QPixmap(side, side)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    body = QRectF(result.rect()).adjusted(Shadow.REACH, Shadow.REACH, -Shadow.REACH, -Shadow.REACH)
    outside = Shadow.REACH - 4
    inside = Shadow.DROP + 4
    for step in range(outside, -inside, -1):
        # Many thin layers add up to a soft edge. They go on below the panel,
        # otherwise a flat stripe would show under it.
        share = (outside - step) / (outside + inside)
        area = body.adjusted(-step, -step, step, step)
        painter.fillPath(look.smooth_rect(area, max(2, radius + step)), look.mixed("#000000", 0.04 * share * share))
    painter.end()
    return result


class Shadow(QWidget):
    """A window of its own below the panel. The mouse goes through it."""

    REACH = 34
    DROP = 8

    def __init__(self):
        super().__init__(None, (
            Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._radius = 20

    def follow(self, body: QRect, radius: float) -> None:
        self._radius = max(4, round(radius))
        reach = self.REACH
        self.setGeometry(body.adjusted(-reach, -reach + self.DROP, reach, reach + self.DROP))
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        picture = _shadow(self._radius)
        side = picture.width()
        edge = min(side // 2 - 1, self.width() // 2, self.height() // 2)
        width, height = self.width(), self.height()
        inside = side - 2 * edge
        columns = ((0, edge, 0, edge), (edge, width - 2 * edge, edge, inside), (width - edge, edge, side - edge, edge))
        rows = ((0, edge, 0, edge), (edge, height - 2 * edge, edge, inside), (height - edge, edge, side - edge, edge))
        for x, w, from_x, from_w in columns:
            for y, h, from_y, from_h in rows:
                if w > 0 and h > 0:
                    painter.drawPixmap(QRect(x, y, w, h), picture, QRect(from_x, from_y, from_w, from_h))
