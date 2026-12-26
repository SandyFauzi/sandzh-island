"""What is playing, with its controls and the volume of Windows."""

from __future__ import annotations

import time
from typing import Dict

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

import look
import native
from look import DARK as theme
from parts import Bar, Cover, Elided, RoundButton, Symbol, ThickSlider, empty_cover, painter_for

from .base import CORNER, Page

COVER = 92
_KEYS = {"previous": 0xB1, "play": 0xB3, "next": 0xB0}


class Wave(QWidget):
    """The bars of the closed Island, also on this page."""

    def __init__(self, island):
        super().__init__()
        self._island = island
        self.setFixedSize(26, 19)
        self.hide()

    def paintEvent(self, _event) -> None:
        live = self._island.live
        live.levels.draw(painter_for(self), QRectF(self.rect()), live.tint)


class MediaPage(Page):
    symbol = "music"
    word = "Media"

    def __init__(self, island):
        super().__init__(island)
        self.column.setSpacing(0)
        self.column.addLayout(self._head())
        self.column.addSpacing(16)
        self.column.addWidget(self._timeline())
        self.column.addSpacing(8)
        self.column.addLayout(self._transport())
        self.column.addSpacing(12)
        self.column.addLayout(self._volume())
        self.column.addSpacing(10)

    # ------------------------------------------------------------------ parts

    def _head(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(4, 18, 0, 0)
        row.setSpacing(16)
        self.cover = Cover(COVER)
        row.addWidget(self.cover)
        words = QVBoxLayout()
        words.setSpacing(3)
        words.setContentsMargins(0, 33, 4, 0)
        self.title = Elided("Not playing", 19, weight=look.BOLD)
        self.artist = Elided("", 14, theme.soft)
        self.wave = Wave(island=self.island)
        second = QHBoxLayout()
        second.setSpacing(12)
        second.addWidget(self.artist, 1)
        second.addWidget(self.wave)
        words.addWidget(self.title)
        words.addLayout(second)
        words.addStretch()
        row.addLayout(words, 1)
        return row

    def _timeline(self) -> QWidget:
        self.timeline = QWidget()
        column = QVBoxLayout(self.timeline)
        column.setContentsMargins(4, 0, 4, 0)
        column.setSpacing(5)
        self.bar = Bar("Place in the song")
        column.addWidget(self.bar)
        times = QHBoxLayout()
        self.elapsed = look.label("", 12, theme.soft)
        self.remaining = look.label("", 12, theme.soft)
        for text in (self.elapsed, self.remaining):
            text.setFixedHeight(16)
        times.addWidget(self.elapsed)
        times.addStretch()
        times.addWidget(self.remaining)
        column.addLayout(times)
        return self.timeline

    def _transport(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(20)
        row.addStretch()
        self.buttons = {}
        for name, title in (("previous", "Previous"), ("play", "Play"), ("next", "Next")):
            side = 60 if name == "play" else 52
            button = RoundButton(name, title, lambda key=_KEYS[name]: native.media_key(key), side, 38 if name == "play" else 30)
            self.buttons[name] = button
            row.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()
        return row

    def _volume(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(4, 0, 4, 0)
        row.setSpacing(12)
        self.quiet = Symbol("quiet", theme.soft, 18)
        self.loud = Symbol("loud", theme.soft, 18)
        self.volume = ThickSlider("Volume of Windows")
        # The sound device can be another one later.
        self.volume.valueChanged.connect(lambda value: self.island.audio.set(value))
        row.addWidget(self.quiet)
        row.addWidget(self.volume, 1)
        row.addWidget(self.loud)
        return row

    # ---------------------------------------------------------------- content

    def show_media(self, media: Dict) -> None:
        title = media.get("title")
        self.title.setText(title or "Not playing")
        self.artist.setText(media.get("artist") or ("" if title else "Music and videos from Windows apps appear here."))
        is_playing = bool(media.get("playing"))
        self.cover.show_playing(is_playing)
        self.wave.setVisible(is_playing)
        self.buttons["play"].show_symbol("pause" if is_playing else "play", "Pause" if is_playing else "Play")
        for button in self.buttons.values():
            button.setEnabled(bool(title))
        self._show_timeline(media)

    def _show_timeline(self, media: Dict) -> None:
        timeline = media.get("timeline")
        duration = timeline["duration"] if timeline else 0
        was_shown = not self.timeline.isHidden()
        self.timeline.setVisible(duration > 0)
        if was_shown != (duration > 0):
            self.island.fit_page()
        if duration <= 0:
            return
        place = timeline["position"]
        if media.get("playing") and timeline["updated"] > 0:
            place += max(0, time.time() - timeline["updated"]) * timeline["rate"]
        place = max(0, min(duration, place))
        self.bar.set_share(place / duration)
        self.elapsed.setText(time_text(place))
        # Whole seconds, so both times always add up to the length of the song.
        self.remaining.setText("−" + time_text(int(duration) - int(place)))

    def show_cover(self, picture) -> None:
        self.cover.show_picture(picture or empty_cover(COVER, 2.0))
        self.bar.set_colour(self.island.live.tint)

    def show_volume(self, volume) -> None:
        self.volume.setEnabled(volume is not None)
        if volume is None:
            self.volume.setToolTip("No sound device was found.")
            return
        value, is_muted = volume
        self.volume.setToolTip("Muted" if is_muted else f"{value} %")
        if not self.volume.isSliderDown():
            self.volume.blockSignals(True)
            self.volume.setValue(value)
            self.volume.blockSignals(False)


def time_text(seconds: float) -> str:
    whole = int(seconds)
    if whole >= 3600:
        return f"{whole // 3600}:{whole // 60 % 60:02d}:{whole % 60:02d}"
    return f"{whole // 60}:{whole % 60:02d}"
