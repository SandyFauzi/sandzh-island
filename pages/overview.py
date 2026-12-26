"""Time, battery, load of the computer, network and folders."""

from __future__ import annotations

import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import psutil
from PyQt6.QtCore import QStandardPaths, Qt
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

import look
from look import DARK as theme
from parts import Battery, Ring, RollingLabel, Shortcut, Symbol, Tile

from .base import CORNER, Page

_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December")
# From here on the temperature is shown in orange.
_HOT = 85
_GIGABYTE = 2 ** 30


class Gauge(QWidget):
    """A ring with its name and two facts below."""

    def __init__(self, name: str):
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(1)
        self.ring = Ring(f"{name} load", 68, 6, 18)
        column.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addSpacing(8)
        self.name = look.label(name, 13, weight=look.MEDIUM)
        self.fact = look.label("–", 12, theme.text)
        self.detail = look.label("–", 12, theme.soft)
        for text in (self.name, self.fact, self.detail):
            text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            column.addWidget(text)

    def show_load(self, load: Optional[float]) -> None:
        self.ring.show_value(load, f"{load:.0f}%" if load is not None else "–")

    def show_facts(self, fact: str, detail: str, is_hot: bool = False) -> None:
        self.fact.setText(fact)
        self.fact.setStyleSheet(f"color: {theme.orange if is_hot else theme.text};")
        self.detail.setText(detail)


class OverviewPage(Page):
    symbol = "gauge"
    word = "Overview"

    def __init__(self, island):
        super().__init__(island)
        self.column.addLayout(self._head())
        self.column.addWidget(self._load())
        self.column.addWidget(self._network())
        self.column.addLayout(self._shortcuts())
        self.column.addSpacing(6)
        self.cpu_temperature: Optional[float] = None
        self.gpu: Dict = {}
        self._last_sample = 0.0
        self._last_traffic = (time.monotonic(), psutil.net_io_counters())
        psutil.cpu_percent(None)

    # ------------------------------------------------------------------ parts

    def _head(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(4, 11, 4, 4)
        words = QVBoxLayout()
        words.setSpacing(0)
        self.clock = RollingLabel(48, 54)
        self.date = look.label("", 14, theme.soft)
        words.addWidget(self.clock)
        words.addWidget(self.date)
        row.addLayout(words, 1)
        self.power = QWidget()
        power = QHBoxLayout(self.power)
        power.setContentsMargins(0, 0, 0, 0)
        power.setSpacing(8)
        self.power_source = look.label("", 13, theme.soft)
        self.battery = Battery()
        power.addWidget(self.power_source)
        power.addWidget(self.battery)
        row.addWidget(self.power, 0, Qt.AlignmentFlag.AlignBottom)
        return row

    def _load(self) -> Tile:
        tile = Tile(padding=(6, 16, 6, 13))
        row = QHBoxLayout()
        row.setSpacing(0)
        self.gauges = {}
        for name in ("CPU", "GPU", "RAM", "VRAM"):
            self.gauges[name] = Gauge(name)
            row.addWidget(self.gauges[name], 1)
        tile.box.addLayout(row)
        self.gauges["CPU"].setToolTip("The clock is the one that Windows reports.\n"
                                      "The temperature needs LibreHardwareMonitor or OpenHardwareMonitor.")
        return tile

    def _network(self) -> Tile:
        tile = Tile(padding=(14, 0, 14, 0))
        tile.setFixedHeight(42)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(look.label("Network", 13, weight=look.MEDIUM))
        row.addStretch()
        self.speeds = {}
        for name, symbol in (("down", "arrow-down"), ("up", "arrow-up")):
            row.addWidget(Symbol(symbol, theme.soft, 14))
            self.speeds[name] = look.label("0 KB/s", 13)
            self.speeds[name].setAccessibleName(f"Network {name}")
            self.speeds[name].setMinimumWidth(66)
            row.addWidget(self.speeds[name])
        tile.box.addLayout(row)
        return tile

    def _shortcuts(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        code = Path("S:/Code")
        if code.is_dir():
            row.addWidget(Shortcut("code", "S:\\Code", lambda: self.island.open_path(code)))
        else:
            documents = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
            row.addWidget(Shortcut("folder", "Documents", lambda: self.island.open_path(documents)))
        self.downloads = Shortcut("download", "Downloads", lambda: self.island.open_path(self.island.downloads))
        row.addWidget(self.downloads)
        row.addWidget(Shortcut("settings", "Settings", lambda: os.startfile("ms-settings:")))
        return row

    # ---------------------------------------------------------------- content

    def show_time(self, now: datetime) -> None:
        self.clock.setText(now.strftime("%H:%M"))
        self.date.setText(f"{_DAYS[now.weekday()]}, {now.day} {_MONTHS[now.month - 1]}")

    def show_battery(self, battery) -> None:
        self.power.setVisible(battery is not None)
        if battery is not None:
            self.battery.show_charge(battery.percent, battery.power_plugged)
            self.power_source.setText("Plugged in" if battery.power_plugged else "On battery")

    def show_downloads(self, count: int) -> None:
        self.downloads.say(f"{count} loading" if count else "Downloads")

    def wake(self) -> None:
        """The next refresh measures at once."""
        self._last_sample = 0.0
        for gauge in self.gauges.values():
            gauge.ring.empty()

    def refresh(self) -> None:
        now = time.monotonic()
        if now - self._last_sample < 2:
            return
        self._last_sample = now
        memory = psutil.virtual_memory()
        self.gauges["CPU"].show_load(psutil.cpu_percent(None))
        self.gauges["RAM"].show_load(memory.percent)
        self.gauges["RAM"].show_facts(f"{memory.used / _GIGABYTE:.1f} GB", f"of {memory.total / _GIGABYTE:.1f} GB")
        self._show_traffic(now)
        self.show_sensors()

    def _show_traffic(self, now: float) -> None:
        before, last = self._last_traffic
        traffic = psutil.net_io_counters()
        seconds = max(0.1, now - before)
        self.speeds["down"].setText(speed_text((traffic.bytes_recv - last.bytes_recv) / seconds))
        self.speeds["up"].setText(speed_text((traffic.bytes_sent - last.bytes_sent) / seconds))
        self._last_traffic = now, traffic

    def show_sensors(self) -> None:
        frequency = psutil.cpu_freq()
        clock = f"{frequency.current / 1000:.2f} GHz" if frequency else ""
        heat = self.cpu_temperature
        if heat is None:
            self.gauges["CPU"].show_facts(clock or "–", "")
        else:
            self.gauges["CPU"].show_facts(f"{heat:.0f} °C", clock, heat >= _HOT)

        gpu = self.gpu
        self.gauges["GPU"].show_load(gpu.get("load"))
        heat = gpu.get("temperature")
        clock = f"{gpu['clock']} MHz" if gpu.get("clock") is not None else ""
        self.gauges["GPU"].show_facts(f"{heat} °C" if heat is not None else "–", clock, heat is not None and heat >= _HOT)
        self.gauges["GPU"].setToolTip(gpu.get("name", "No sensor of a graphics card was found."))

        used = gpu.get("memory_used")
        total = gpu.get("memory_total")
        if used is not None and total:
            self.gauges["VRAM"].show_load(100 * used / total)
            self.gauges["VRAM"].show_facts(f"{used / _GIGABYTE:.1f} GB", f"of {total / _GIGABYTE:.1f} GB")
        else:
            self.gauges["VRAM"].show_load(None)
            self.gauges["VRAM"].show_facts("–", "")


def speed_text(rate: float) -> str:
    kilobytes = max(0.0, rate) / 1000
    if kilobytes >= 1000:
        return f"{kilobytes / 1000:.1f} MB/s"
    return f"{kilobytes:.0f} KB/s"
