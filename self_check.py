"""Checks the packed program: SandzhIsland.exe --self-check <folder>

Writes one picture of every page and a report, with settings of its own, and
converts one small text file if Sandzh Convert is installed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QFontInfo
from PyQt6.QtWidgets import QApplication

import look
import native
from parts import TabBar


def start(island, folder: Path) -> None:
    report = {"status": "passed", "problems": [], "sizes": {}}
    report["sensors_rest_while_closed"] = not island.sensor_worker.active
    waiting = list(island.pages)

    def problem(text: str) -> None:
        report["status"] = "failed"
        report["problems"].append(text)

    def next_page() -> None:
        if not waiting:
            convert_sample()
            return
        island.show_page(waiting.pop(0))
        QTimer.singleShot(2500 if island.page is island.overview else 900, record)

    def record() -> None:
        name = island.page.word
        report["sizes"][name] = [island.width(), island.height()]
        ratio = island.devicePixelRatioF()
        if native.window_size(island.winId()) != (round(island.width() * ratio), round(island.height() * ratio)):
            problem(f"{name}: Windows and Qt disagree about the size")
        if island.height() != island.page.wanted_height() + TabBar.HEIGHT:
            problem(f"{name}: the page does not fit")
        island.grab().save(str(folder / f"{name.lower()}.png"))
        next_page()

    def convert_sample() -> None:
        """The packed program must be able to start Python outside of its own folder."""
        page = island.convert
        if page is None:
            finish()
            return
        sample = folder / "sample.txt"
        sample.write_text("Made by the self check.", encoding="utf-8")
        steps = {"left": 120, "is_started": False}
        timer = QTimer(island)

        def look_again() -> None:
            steps["left"] -= 1
            if page.batches and not steps["is_started"]:
                steps["is_started"] = True
                page.batches[0].choose("html")
                page.convert()
            is_done = steps["is_started"] and not page.is_converting
            if is_done or steps["left"] == 0:
                timer.stop()
                report["converted"] = page.outputs
                if not page.outputs:
                    problem("Convert: " + page.status.text())
                island.grab().save(str(folder / "converted.png"))
                finish()

        timer.timeout.connect(look_again)
        timer.start(250)
        island.show_page(page)
        page.add([str(sample)])

    def finish() -> None:
        report["font"] = QFontInfo(island.overview.date.font()).family()
        if report["font"] != look.font_family():
            problem("The wrong font is used")
        report["media"] = island.media.get("available", False)
        report["volume"] = island.audio.read()
        report["gpu"] = island.overview.gpu
        report["localsend"] = bool(island.localsend)
        report["convert"] = island.convert is not None
        report["screens"] = len(QApplication.screens())
        report["packed"] = bool(getattr(sys, "frozen", False))
        (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        island.quit()

    def begin() -> None:
        island.pinned = True
        island.expand(True)
        waiting.pop(0)
        QTimer.singleShot(2500, record)

    QTimer.singleShot(1500, begin)
