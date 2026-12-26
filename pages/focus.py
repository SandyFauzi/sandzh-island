"""A timer for working without interruption."""

from __future__ import annotations

from datetime import datetime, timedelta

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout

from core import FocusTimer
from look import DARK as theme
from parts import Ring, Segments, WordButton

from .base import Page

_MINUTES = (5, 15, 25, 45, 60)


class FocusPage(Page):
    symbol = "timer"
    word = "Focus"

    def __init__(self, island):
        super().__init__(island)
        self.timer = FocusTimer()
        self.add_title("Focus")
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.reset_button = WordButton("Reset", theme.soft, self.reset)
        self.ring = Ring("Time left", 176, 9, 44, theme.orange)
        self.start_button = WordButton("Start", theme.green, self.toggle)
        row.addWidget(self.reset_button, 0, Qt.AlignmentFlag.AlignBottom)
        row.addStretch()
        row.addWidget(self.ring)
        row.addStretch()
        row.addWidget(self.start_button, 0, Qt.AlignmentFlag.AlignBottom)
        self.column.addLayout(row)
        self.column.addSpacing(4)
        self.length = Segments("Length", [(minutes, f"{minutes} min") for minutes in _MINUTES], 25)
        self.length.changed.connect(self._set_length)
        self.column.addWidget(self.length)
        self.column.addSpacing(6)
        self.show_timer()

    def _set_length(self, minutes: int) -> None:
        self.timer.reset(minutes)
        self.show_timer()

    def is_running(self) -> bool:
        return self.timer.deadline is not None

    def toggle(self) -> None:
        if self.is_running():
            self.timer.pause()
        else:
            self.timer.start()
        self.island.refresh()

    def start_again(self) -> None:
        self.timer.reset(self.length.value())
        self.toggle()

    def reset(self) -> None:
        self.timer.reset(self.length.value())
        self.island.refresh()

    def text(self) -> str:
        seconds = self.timer.seconds()
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def show_timer(self) -> None:
        seconds = self.timer.seconds()
        is_fresh = seconds == self.timer.duration
        if self.is_running():
            state = "until " + (datetime.now() + timedelta(seconds=seconds)).strftime("%H:%M")
            self.start_button.say("Pause", theme.orange)
        elif seconds == 0:
            state = "Done"
            self.start_button.say("Start", theme.green)
        else:
            state = "" if is_fresh else "Paused"
            self.start_button.say("Start" if is_fresh else "Resume", theme.green)
        self.ring.show_value(100 * seconds / self.timer.duration, self.text(), state)
        self.reset_button.setEnabled(not is_fresh or self.is_running())
        self.length.setEnabled(not self.is_running() and (is_fresh or seconds == 0))
