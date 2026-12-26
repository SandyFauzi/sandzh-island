"""What the closed Island shows: a scene for every event, and which one wins.

A scene knows its size, so the Island changes its shape with the event. Two
lasting activities share the place: the second one sits in a bubble beside.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, List, Optional, Tuple

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen

import icons
import look
from look import DARK as theme
from motion import Motion
from parts import Rolling, draw_battery, empty_cover, tint_of

HEIGHT = 40
WIDEST = 380
_LINE = QPointF

# Seconds.
_MESSAGE = 3.2
_ALERT = 9.0
_SONG = 3.6
# Between two songs the player is silent for a moment; the Island waits for it.
_PATIENCE = 3.0


@dataclass
class Button:
    """A round button inside a scene."""
    symbol: str
    title: str
    colour: str
    action: Callable[[], None]
    # Where it was painted, in the coordinates of the window.
    place: QRectF = field(default_factory=QRectF)


@dataclass
class Scene:
    # Another key blends the old content into the new one.
    key: str
    width: float
    draw: Callable[[QPainter, QRectF], None]
    height: float = HEIGHT
    # Word of the page that a click opens.
    page: str = ""
    label: str = ""
    # A line at the edge gives way to this scene.
    is_live: bool = True
    # Stays visible even if lasting activities are switched off.
    is_urgent: bool = False
    buttons: Tuple[Button, ...] = ()
    # Draws the small version for the bubble.
    draw_small: Optional[Callable[[QPainter, QRectF], None]] = None


# ---------------------------------------------------------------------------
# Small drawings
# ---------------------------------------------------------------------------

def symbol_at(painter: QPainter, name: str, colour: str, middle: QPointF, side: float) -> None:
    picture = icons.pixmap(name, colour, math.ceil(side), 2.0)
    area = QRectF(middle.x() - side / 2, middle.y() - side / 2, side, side)
    painter.drawPixmap(area, picture, QRectF(picture.rect()))


def draw_tick(painter: QPainter, colour: str, side: float, share: float) -> None:
    """Around the origin, drawn from left to right like with a pen."""
    points = (QPointF(-0.33 * side, 0.02 * side), QPointF(-0.09 * side, 0.27 * side), QPointF(0.35 * side, -0.24 * side))
    first = math.dist((points[0].x(), points[0].y()), (points[1].x(), points[1].y()))
    second = math.dist((points[1].x(), points[1].y()), (points[2].x(), points[2].y()))
    way = max(0.0, min(1.0, share)) * (first + second)
    if way <= 0:
        return
    path = QPainterPath(points[0])
    path.lineTo(points[0] + (points[1] - points[0]) * min(1.0, way / first))
    if way > first:
        path.lineTo(points[1] + (points[2] - points[1]) * ((way - first) / second))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(colour), 0.105 * side, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(path)


def ring_at(painter: QPainter, share: float, colour: str, area: QRectF, thickness: float) -> None:
    half = thickness / 2
    inside = area.adjusted(half, half, -half, -half)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(look.mixed(colour, 0.28), thickness))
    painter.drawEllipse(inside)
    if share > 0:
        painter.setPen(QPen(QColor(colour), thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(inside, 90 * 16, round(-360 * 16 * min(1.0, share)))


def words(painter: QPainter, area: QRectF, text: str, size: float = 14, colour: str = theme.text, weight=look.MEDIUM,
          align=Qt.AlignmentFlag.AlignLeft) -> None:
    painter.setFont(look.font(size, weight))
    painter.setPen(QColor(colour))
    shown = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, max(0, int(area.width()) + 1))
    painter.drawText(area, align | Qt.AlignmentFlag.AlignVCenter, shown)


def width_of(text: str, size: float = 14, weight=look.MEDIUM) -> float:
    return look.QFontMetricsF(look.font(size, weight)).horizontalAdvance(text)


# ---------------------------------------------------------------------------
# The sound that is playing
# ---------------------------------------------------------------------------

class Levels(QObject):
    """Five bars that follow the real loudness of Windows. They rest when nothing is heard."""

    COUNT = 5
    _SPEEDS = (7.1, 9.7, 6.2, 11.3, 8.3)

    def __init__(self, parent: QObject, read_level: Callable[[], float], on_frame: Callable[[], None]):
        super().__init__(parent)
        self._read_level = read_level
        self._on_frame = on_frame
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._advance)
        self._loudest = 0.05
        self._phases = [random.uniform(0, 6.28) for _ in range(self.COUNT)]
        self.bars: List[float] = [0.0] * self.COUNT

    def listen(self, is_wanted: bool) -> None:
        is_wanted = is_wanted and look.moves()
        if is_wanted == self._timer.isActive():
            return
        if is_wanted:
            self._timer.start()
        else:
            self._timer.stop()
            self.bars = [0.0] * self.COUNT

    def _advance(self) -> None:
        level = self._read_level()
        # Quiet music moves the bars as much as loud music.
        self._loudest = max(0.05, level, self._loudest * 0.995)
        share = (level / self._loudest) ** 1.4
        now = time.perf_counter()
        for number in range(self.COUNT):
            # One loudness for all bars would look like a block, so each bar takes its own part of it.
            part = 0.62 + 0.38 * math.sin(now * self._SPEEDS[number] + self._phases[number])
            goal = share * part
            speed = 0.65 if goal > self.bars[number] else 0.28
            self.bars[number] += (goal - self.bars[number]) * speed
        self._on_frame()

    def draw(self, painter: QPainter, area: QRectF, colour: str) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colour))
        step = area.width() / self.COUNT
        thickness = step * 0.62
        for number, value in enumerate(self.bars):
            height = thickness + (area.height() - thickness) * value
            bar = QRectF(area.x() + number * step + (step - thickness) / 2, area.center().y() - height / 2, thickness, height)
            painter.drawRoundedRect(bar, thickness / 2, thickness / 2)


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------

class Live:
    """Chooses the scene of the closed Island."""

    def __init__(self, island):
        self._island = island
        self.levels = Levels(island, island.audio_level, self._sound_moved)
        self.tint = theme.text
        self._event: Optional[Scene] = None
        self._event_ends = 0.0
        self._heard = 0.0
        self._title = ""
        self._timer_text = Rolling(island)
        self._clock_text = Rolling(island)
        self._percent_text = Rolling(island)
        self._values = Motion(island, island.update)
        self._values.add("volume", 0.0, 0.32, 0.72, 0.1)
        self._values.add("battery", 0.0, 0.9, 0.9, 0.2)
        # The symbol of an event: it pops up, a tick is drawn, a clock swings.
        self._values.add("pop", 1.0, 0.42, 0.48, 0.004)
        self._values.add("stroke", 1.0, 0.62, 1.0, 0.004)
        self._values.add("swing", 0.0, 0.30, 0.13, 0.05)
        self._is_muted = False

    # ------------------------------------------------------------- the choice

    def activities(self) -> List[Scene]:
        """What lasts, the most important first."""
        island = self._island
        found = []
        if island.convert is not None and island.convert.is_converting:
            found.append(self._converting())
        if island.focus.is_running():
            found.append(self._focus())
        if island.media.get("playing"):
            self._heard = time.monotonic()
        if island.media.get("title") and time.monotonic() - self._heard < _PATIENCE:
            found.append(self._music())
        return found

    def scene(self) -> Scene:
        event = self.event()
        if event is not None:
            return event
        activities = self.activities()
        return activities[0] if activities else self.clock()

    def second(self) -> Optional[Scene]:
        """The activity for the bubble. A wide scene needs the whole place."""
        activities = self.activities()
        if self.event() is not None or len(activities) < 2:
            return None
        return activities[1]

    def event(self) -> Optional[Scene]:
        if self._event is not None and time.monotonic() >= self._event_ends:
            self._event = None
        return self._event

    def time_left(self) -> int:
        """Until the event is over, in milliseconds."""
        return max(20, round(1000 * (self._event_ends - time.monotonic())) + 20)

    def _show(self, scene: Scene, seconds: float) -> None:
        current = self.event()
        if current is not None and current.is_urgent and not scene.is_urgent:
            # A copied text must not cover the end of the timer.
            return
        self._event = scene
        self._event_ends = time.monotonic() + seconds
        self._island.show_activity()

    def dismiss(self) -> None:
        self._event = None
        self._island.show_activity()

    def _sound_moved(self) -> None:
        self._island.sound_moved()

    # ----------------------------------------------------------------- events

    def _pop_symbol(self, is_ringing: bool = False) -> None:
        self._values.springs["pop"].jump(0.4)
        self._values.go("pop", 1.0)
        self._values.springs["stroke"].jump(0.0)
        self._values.go("stroke", 1.0)
        if is_ringing:
            self._values.push("swing", 430)

    def _draw_symbol(self, painter: QPainter, key: str, name: str, colour: str, middle: QPointF, side: float) -> None:
        # An event that is just fading out keeps its finished symbol.
        is_new = self._event is not None and self._event.key == key
        painter.save()
        painter.translate(middle)
        if is_new:
            painter.rotate(self._values["swing"])
            size = max(0.1, self._values["pop"])
            painter.scale(size, size)
        if name == "check":
            draw_tick(painter, colour, side, self._values["stroke"] if is_new else 1.0)
        else:
            symbol_at(painter, name, colour, _LINE(0, 0), side)
        painter.restore()

    def message(self, text: str, symbol: str = "", colour: str = theme.text, seconds: float = _MESSAGE) -> None:
        width = min(WIDEST, width_of(text) + (62 if symbol else 38))
        key = f"message {text}"

        def draw(painter: QPainter, area: QRectF) -> None:
            begin = 18
            if symbol:
                self._draw_symbol(painter, key, symbol, colour, _LINE(area.x() + 23, area.center().y()), 20)
                begin = 42
            words(painter, area.adjusted(begin, 0, -16, 0), text)

        self._pop_symbol()
        self._show(Scene(key, width, draw, label=text), seconds)

    def volume(self, value: int, is_muted: bool) -> None:
        self._is_muted = is_muted
        event = self.event()
        goal = 0 if is_muted else value
        if event is None or event.key != "volume":
            self._values.springs["volume"].jump(goal)
        else:
            # The pill goes along with the bar.
            change = goal - self._values.springs["volume"].goal
            self._island.knock(max(-160, min(160, 14 * change)), 0)
        self._values.go("volume", goal)

        def draw(painter: QPainter, area: QRectF) -> None:
            shown = max(0.0, min(100.0, self._values["volume"]))
            symbol_at(painter, "quiet" if is_muted or value == 0 else "loud", theme.text, _LINE(area.x() + 24, area.center().y()), 21)
            groove = QRectF(area.x() + 46, area.center().y() - 3.5, area.width() - 66, 7)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.pressed))
            painter.drawRoundedRect(groove, 3.5, 3.5)
            if shown > 0.5:
                painter.setBrush(QColor(theme.text))
                painter.drawRoundedRect(QRectF(groove.x(), groove.y(), max(7.0, groove.width() * shown / 100), 7), 3.5, 3.5)

        label = "Muted" if is_muted else f"Volume {value} percent"
        self._show(Scene("volume", 236, draw, page="Media", label=label), 1.8)

    def power(self, charge: float, is_plugged: bool) -> None:
        text = "Charging" if is_plugged else "On battery"
        colour = theme.green if is_plugged else theme.text
        key = f"power {is_plugged}"
        self._values.springs["battery"].jump(0.0 if is_plugged else 100.0)
        self._values.go("battery", charge)

        def draw(painter: QPainter, area: QRectF) -> None:
            self._draw_symbol(painter, key, "bolt", colour, _LINE(area.x() + 24, area.center().y()), 20)
            words(painter, area.adjusted(43, 0, -70, 0), text)
            painter.save()
            painter.translate(area.right() - 59, area.center().y() - 9.5)
            draw_battery(painter, round(charge), self._values["battery"], is_plugged)
            painter.restore()

        self._pop_symbol()
        self._show(Scene(key, 262, draw, page="Overview", label=f"{text}, {charge:.0f} percent"), _MESSAGE)
        self._island.knock(500, 160)

    def song(self, title: str, artist: str) -> None:
        """A new song shows its name for a moment."""
        if title == self._title:
            return
        self._title = title
        if not title:
            return
        width = max(236.0, min(float(WIDEST), 66 + max(width_of(title, 14, look.BOLD), width_of(artist, 13)) + 58))

        def draw(painter: QPainter, area: QRectF) -> None:
            self._draw_cover(painter, QRectF(area.x() + 10, area.center().y() - 20, 40, 40))
            text = area.adjusted(62, 0, -54, 0)
            if artist:
                words(painter, QRectF(text.x(), area.center().y() - 19, text.width(), 20), title, 14, weight=look.BOLD)
                words(painter, QRectF(text.x(), area.center().y() + 1, text.width(), 18), artist, 13, theme.soft, look.QFont.Weight.Normal)
            else:
                words(painter, text, title, 14, weight=look.BOLD)
            self.levels.draw(painter, QRectF(area.right() - 44, area.center().y() - 10, 24, 20), self.tint)

        self._show(Scene(f"song {title}", width, draw, 60, page="Media", label=f"{title}, {artist}"), _SONG)

    def alert(self, title: str, note: str, symbol: str, colour: str, buttons: Tuple[Button, ...], page: str) -> None:
        """Something is finished. It stays longer and has buttons."""
        key = f"alert {title} {note}"

        def draw(painter: QPainter, area: QRectF) -> None:
            middle = area.center().y()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(look.mixed(colour, 0.22))
            painter.drawEllipse(_LINE(area.x() + 42, middle), 26, 26)
            self._draw_symbol(painter, key, symbol, colour, _LINE(area.x() + 42, middle), 28)
            right = area.right() - 14
            for button in reversed(buttons):
                button.place = QRectF(right - 48, middle - 24, 48, 48)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(look.mixed(button.colour, 0.24))
                painter.drawEllipse(button.place)
                symbol_at(painter, button.symbol, button.colour, button.place.center(), 22)
                right -= 56
            text = QRectF(area.x() + 82, area.y(), right - area.x() - 86, area.height())
            words(painter, QRectF(text.x(), middle - 21, text.width(), 21), title, 15, weight=look.BOLD)
            words(painter, QRectF(text.x(), middle + 1, text.width(), 19), note, 13, theme.soft, look.QFont.Weight.Normal)

        scene = Scene(key, WIDEST, draw, 84, page=page, label=f"{title}. {note}", is_urgent=True, buttons=buttons)
        self._pop_symbol(is_ringing=symbol == "timer")
        self._show(scene, _ALERT)
        self._island.knock(900, 260)

    # ------------------------------------------------------ lasting activities

    def _draw_cover(self, painter: QPainter, area: QRectF) -> None:
        picture = self._island.cover or empty_cover(92, 2.0)
        painter.drawPixmap(area, picture, QRectF(picture.rect()))

    def cover_changed(self) -> None:
        self.tint = tint_of(self._island.cover)

    def _music(self) -> Scene:
        def draw(painter: QPainter, area: QRectF) -> None:
            self._draw_cover(painter, QRectF(area.x() + 8, area.center().y() - 13, 26, 26))
            self.levels.draw(painter, QRectF(area.right() - 38, area.center().y() - 9, 24, 18), self.tint)

        def draw_small(painter: QPainter, area: QRectF) -> None:
            self.levels.draw(painter, QRectF(area.center().x() - 10, area.center().y() - 8, 20, 16), self.tint)

        title = self._island.media.get("title") or "Now playing"
        return Scene("music", 168, draw, page="Media", label=f"Playing: {title}", draw_small=draw_small)

    def _focus(self) -> Scene:
        timer = self._island.focus.timer
        text = self._island.focus.text()
        share = timer.seconds() / timer.duration

        def draw(painter: QPainter, area: QRectF) -> None:
            ring_at(painter, share, theme.orange, QRectF(area.x() + 10, area.center().y() - 11, 22, 22), 3.4)
            painter.setFont(look.font(15, look.MEDIUM))
            painter.setPen(QColor(theme.orange))
            self._timer_text.draw(painter, area.adjusted(40, 0, -16, 0), text, Qt.AlignmentFlag.AlignRight)

        def draw_small(painter: QPainter, area: QRectF) -> None:
            ring_at(painter, share, theme.orange, area.adjusted(6, 6, -6, -6), 3)
            minutes = str(math.ceil(timer.seconds() / 60))
            words(painter, area, minutes, 12, theme.orange, look.BOLD, Qt.AlignmentFlag.AlignHCenter)

        return Scene("focus", 156, draw, page="Focus", label=f"Focus, {text} left", draw_small=draw_small)

    def _converting(self) -> Scene:
        share = self._island.convert.share

        def draw(painter: QPainter, area: QRectF) -> None:
            ring_at(painter, share, theme.link, QRectF(area.x() + 10, area.center().y() - 11, 22, 22), 3.4)
            words(painter, area.adjusted(42, 0, -58, 0), "Converting")
            painter.setFont(look.font(14, look.MEDIUM))
            painter.setPen(QColor(theme.link))
            self._percent_text.draw(painter, area.adjusted(100, 0, -16, 0), f"{round(100 * share)}%", Qt.AlignmentFlag.AlignRight)

        def draw_small(painter: QPainter, area: QRectF) -> None:
            ring_at(painter, share, theme.link, area.adjusted(6, 6, -6, -6), 3)
            symbol_at(painter, "convert", theme.link, area.center(), 14)

        return Scene("convert", 190, draw, page="Convert", label="Converting", is_urgent=True, draw_small=draw_small)

    def clock(self) -> Scene:
        now = datetime.now()

        def draw(painter: QPainter, area: QRectF) -> None:
            words(painter, area.adjusted(17, 0, -60, 0), now.strftime("%a %d %b"), colour=theme.soft)
            painter.setFont(look.font(14, look.MEDIUM))
            painter.setPen(QColor(theme.text))
            self._clock_text.draw(painter, area.adjusted(80, 0, -16, 0), now.strftime("%H:%M"), Qt.AlignmentFlag.AlignRight)

        return Scene("clock", 176, draw, label=now.strftime("%A, %H:%M"), is_live=False)
