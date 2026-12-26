"""Movement with springs, as on the iPhone.

A spring keeps its speed when its goal changes, so a movement that is
interrupted turns around softly instead of starting again.
"""

from __future__ import annotations

import math
import time
from typing import Callable, Dict, Optional

from PyQt6.QtCore import QObject, Qt, QTimer
from PyQt6.QtWidgets import QApplication

import look

# The spring is calculated in small steps, otherwise a late frame makes it jump.
_STEP = 0.004
_LONGEST_FRAME = 0.05


class Spring:
    """`response` is about the time to the goal in seconds. `damping` 1 stops there, less swings over it."""

    def __init__(self, value: float, response: float = 0.4, damping: float = 0.75, rest: float = 0.01):
        self.value = value
        self.goal = value
        self.speed = 0.0
        self.response = response
        self.damping = damping
        # Closer to the goal than this counts as arrived.
        self._rest = rest

    def advance(self, seconds: float) -> None:
        pull = (2 * math.pi / self.response) ** 2
        brake = 4 * math.pi * self.damping / self.response
        while seconds > 0:
            step = min(seconds, _STEP)
            self.speed += (pull * (self.goal - self.value) - brake * self.speed) * step
            self.value += self.speed * step
            seconds -= step

    def is_resting(self) -> bool:
        return abs(self.goal - self.value) < self._rest and abs(self.speed) < self._rest * 12

    def jump(self, value: Optional[float] = None) -> None:
        """Straight to the goal, or to `value`."""
        if value is not None:
            self.goal = value
        self.value = self.goal
        self.speed = 0.0


class Motion(QObject):
    """Moves several springs together and calls `on_frame` after every step."""

    def __init__(self, parent: QObject, on_frame: Callable[[], None], on_rest: Optional[Callable[[], None]] = None):
        super().__init__(parent)
        self.springs: Dict[str, Spring] = {}
        self._on_frame = on_frame
        self._on_rest = on_rest
        self._last = 0.0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._advance)

    def add(self, name: str, value: float, response: float = 0.4, damping: float = 0.75, rest: float = 0.01) -> Spring:
        spring = Spring(value, response, damping, rest)
        self.springs[name] = spring
        return spring

    def __getitem__(self, name: str) -> float:
        return self.springs[name].value

    def is_moving(self) -> bool:
        return self._timer.isActive()

    def go(self, name: str, goal: float, response: Optional[float] = None, damping: Optional[float] = None) -> None:
        spring = self.springs[name]
        if goal == spring.goal:
            # The running movement keeps its character.
            if not spring.is_resting():
                self.wake()
            return
        spring.goal = goal
        if response is not None:
            spring.response = response
        if damping is not None:
            spring.damping = damping
        self.wake()

    def push(self, name: str, speed: float) -> None:
        """A knock: the value swings out and comes back."""
        if look.moves():
            self.springs[name].speed += speed
            self.wake()

    def wake(self) -> None:
        if self._timer.isActive():
            return
        if not look.moves():
            self.finish()
            return
        screen = QApplication.primaryScreen()
        rate = screen.refreshRate() if screen is not None else 60
        self._timer.setInterval(max(6, min(16, round(1000 / max(30, rate)))))
        self._last = time.perf_counter()
        self._timer.start()

    def finish(self) -> None:
        """Everything to its goal at once."""
        self._timer.stop()
        for spring in self.springs.values():
            spring.jump()
        self._on_frame()
        if self._on_rest is not None:
            self._on_rest()

    def _advance(self) -> None:
        now = time.perf_counter()
        seconds = min(_LONGEST_FRAME, now - self._last)
        self._last = now
        for spring in self.springs.values():
            spring.advance(seconds)
        if all(spring.is_resting() for spring in self.springs.values()):
            self.finish()
        else:
            self._on_frame()
