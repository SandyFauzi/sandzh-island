"""Uses the real window with settings of its own.

    python smoke_test.py <folder for pictures> [shapes|pages|files]

Nothing is sent, no key is pressed for other programs, and the volume of
Windows stays as it is.
"""

from __future__ import annotations

import base64
import sys
import tempfile
import time
import traceback
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QMimeData, QPointF, QRect, Qt, QTimer, QUrl
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QFontInfo
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QAbstractButton, QApplication, QWidget

import look
import native
from app import DROP_HEIGHT, LINE, WIDTH, Island
from core import Store
from live import HEIGHT, WIDEST
from parts import TabBar, album_cover
from sensors import Nvidia

SETTLED = 1300


def size_of(island: Island):
    """The black body. The window can be wider because of the bubble."""
    return round(island.body.width()), round(island.body.height())


def end_event(island: Island) -> None:
    island.live.dismiss()
    QTest.qWait(SETTLED)


def check_scenes(island: Island, pictures: Path) -> None:
    """Every event and every activity has its own shape, and the line comes back."""
    live = island.live
    screen = island.screen_target().availableGeometry()

    island.live.message("Copied words", "check")
    QTest.qWait(SETTLED)
    message = size_of(island)
    assert message == island.target_size() and message[1] == HEIGHT and message[0] < 200, message
    live.message("A very long note " * 20)
    QTest.qWait(SETTLED)
    assert size_of(island)[0] == WIDEST
    end_event(island)
    assert size_of(island) == LINE

    live.volume(40, False)
    QTest.qWait(SETTLED)
    assert live.scene().key == "volume" and island._second is None
    live.volume(60, False)
    QTest.qWait(SETTLED)
    assert live._values["volume"] == 60
    live.power(55, True)
    QTest.qWait(1500)
    assert live.scene().key == "power True" and live._values["battery"] == 55
    end_event(island)

    # A new song shows its name once, then only cover and bars stay.
    song = {"title": "A song", "artist": "Somebody", "playing": True, "timeline": None}
    island._take_media(dict(song))
    assert live.scene().key == "song A song"
    end_event(island)
    assert live.scene().key == "music"
    island._take_media(dict(song))
    assert live.scene().key == "music"
    assert live.levels._timer.isActive()

    # Two activities: the second one floats beside the first one.
    assert island.bubble.isEmpty()
    island.focus.toggle()
    island.show_activity()
    QTest.qWait(1000)
    assert live.scene().key == "focus" and live.second().key == "music"
    assert island.bubble.left() > island.body.right() and island.bubble_shadow.isVisible()
    assert screen.contains(island.geometry())
    middle = island.x() + island.body.center().x()
    assert abs(middle - screen.center().x()) <= 1.5, middle
    island.grab().save(str(pictures / "two.png"))
    island.focus.toggle()
    island.focus.reset()
    island.show_activity()
    QTest.qWait(1000)
    assert island.bubble.isEmpty() and not island.bubble_shadow.isVisible()

    # Switched off, only important things leave the line.
    island.set_option("activities", False)
    QTest.qWait(SETTLED)
    assert size_of(island) == LINE and not live.levels._timer.isActive()
    live.message("Plain")
    assert island.shape() == "line"
    island._focus_ended()
    QTest.qWait(SETTLED)
    assert island.shape() == "pill" and len(live.scene().buttons) == 2
    # Nothing covers an alert, and its button works.
    live.message("Plain")
    assert live.scene().is_urgent
    assert screen.contains(island.geometry())
    place = live.scene().buttons[0].place.center().toPoint()
    QTest.mouseClick(island, Qt.MouseButton.LeftButton, pos=place)
    assert island.focus.is_running() and live.event() is None and not island.is_open
    island.focus.toggle()
    island.focus.reset()
    island._media_stopped()
    island.set_option("activities", True)
    QTest.qWait(SETTLED)
    assert size_of(island) == LINE


def check_fit(island: Island) -> None:
    """Every visible control lies inside its page, and Windows sees the same size as Qt."""
    ratio = island.devicePixelRatioF()
    assert native.window_size(island.winId()) == (round(island.width() * ratio), round(island.height() * ratio))
    assert island.height() == island.page.wanted_height() + TabBar.HEIGHT, (island.height(), island.page.wanted_height())
    for control in island.page.findChildren(QWidget):
        if not control.isVisible() or not control.visibleRegion().boundingRect().isValid():
            continue
        place = QRect(control.mapTo(island.page, control.rect().topLeft()), control.size())
        is_in_list = any(scroll.isAncestorOf(control) for scroll in _lists(island.page))
        assert is_in_list or island.page.rect().contains(place), (island.page.word, type(control).__name__, place)


def _lists(page: QWidget):
    from PyQt6.QtWidgets import QScrollArea
    return page.findChildren(QScrollArea)


def drag(kind, island: Island, files, x: float):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(file)) for file in files])
    place = QPointF(x, 60)
    if kind is QDragEnterEvent:
        place = place.toPoint()
    event = kind(place, Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    event.data = data
    return event


# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------

def shapes(island: Island, folder: Path, pictures: Path) -> None:
    assert size_of(island) == LINE and island.y() == island.screen_target().availableGeometry().top()
    island.expand(True)
    QTest.qWait(SETTLED)
    check_fit(island)
    assert island.width() == WIDTH and not island.content.isHidden() and island._picture is None
    assert island.shadow.isVisible()

    # Fast changes end in the last wanted shape and stop the sensors.
    for is_open in (False, True, False, True, False):
        island.expand(is_open)
        QTest.qWait(60)
    QTest.qWait(SETTLED)
    assert size_of(island) == LINE and island.content.isHidden() and not island.sensor_worker.active
    assert not island.shadow.isVisible()

    check_scenes(island, pictures)

    island.set_option("edge_bar", False)
    QTest.qWait(SETTLED)
    assert island.live.scene().key == "clock" and size_of(island) == island.target_size()

    for screen in QApplication.screens():
        island.set_screen(screen.name())
        assert screen.availableGeometry().contains(island.geometry())
    island.set_offset(64)
    assert island.y() == island.screen_target().availableGeometry().top() + 64
    island.set_option("glass", True)
    island.set_option("glass", False)
    island.set_bar_colour("#55E6A5")
    saved = Store(island.store.path).data
    assert (saved["offset"], saved["glass"], saved["edge_bar"], saved["bar_color"]) == (64, False, False, "#55e6a5")

    titles = [action.text() for action in island._make_menu().actions() if action.text()]
    assert len(titles) >= 13 and "Quit" in titles, titles
    island.set_pinned(True)
    QTest.qWait(SETTLED)
    assert island.is_open and Store(island.store.path).data["pinned"]
    QTest.keyClick(island, Qt.Key.Key_Escape)
    QTest.qWait(SETTLED)
    assert not island.is_open and not Store(island.store.path).data["pinned"]

    island.toggle_hidden()
    assert not island.isVisible() and not island.shadow.isVisible()
    island.reveal()
    QTest.qWait(SETTLED)
    assert island.isVisible() and island.is_open


def check_focus(island: Island) -> None:
    """Only the keyboard shows the ring, and it never jumps to another button."""
    tabs = island.tab_bar.group.buttons()
    with patch("native.focus_key_down", return_value=True):
        tabs[4].setFocus(Qt.FocusReason.TabFocusReason)
        assert QApplication.focusWidget() is tabs[4]
    QTest.mouseClick(tabs[2], Qt.MouseButton.LeftButton)
    QTest.qWait(SETTLED)
    assert not isinstance(QApplication.focusWidget(), QAbstractButton)

    page = island.page
    button = next(part for part in page.findChildren(QAbstractButton) if part.isVisible() and part.isEnabled())
    with patch("native.focus_key_down", return_value=True):
        button.setFocus(Qt.FocusReason.TabFocusReason)
        assert QApplication.focusWidget() is button
    island.show_page(island.overview)
    QTest.qWait(SETTLED)
    assert not isinstance(QApplication.focusWidget(), QAbstractButton)


def pages(island: Island, folder: Path, pictures: Path) -> None:
    island.expand(True)
    QTest.qWait(SETTLED)
    info = QFontInfo(island.overview.date.font())
    assert info.family() == look.font_family() and not info.italic(), info.family()

    gpu = Nvidia()
    island._show_gpu(gpu.read())
    gpu.close()
    for gauge in island.overview.gauges.values():
        gauge.show_load(100)
        gauge.show_facts("100.0 GB", "of 100.0 GB")
    island.overview.speeds["down"].setText("100.0 MB/s")
    check_fit(island)
    island._show_gpu({"available": False})
    assert island.overview.gauges["GPU"].ring.text == "–"
    island.grab().save(str(pictures / "overview.png"))

    for number, page in enumerate(island.pages):
        island.tab_bar.group.button(number).click()
        QTest.qWait(SETTLED)
        assert island.page is page
        check_fit(island)
        assert island.sensor_worker.active == (page is island.overview)

    island.activateWindow()
    assert QTest.qWaitForWindowActive(island)
    check_focus(island)

    media = island.media_page
    island.show_page(media)
    timeline = {"duration": 240, "position": 75, "updated": time.time(), "rate": 1.0}
    title = "A long title with Unicode Ω " * 24
    island._take_media({"title": title, "artist": "Long artist " * 20, "playing": True, "timeline": timeline})
    assert media.elapsed.text() == "1:15" and media.remaining.text() == "−2:45"
    QTest.qWait(SETTLED)
    check_fit(island)
    assert media.title.text().endswith("…") and media.title.toolTip() == title
    assert media.buttons["play"].symbol == "pause"
    picture = folder / "cover.png"
    island.windowIcon().pixmap(64, 64).save(str(picture))
    encoded = base64.b64encode(picture.read_bytes()).decode("ascii")
    assert album_cover(encoded, 92, 2.0).width() == 184
    assert album_cover("bm90IGEgcGljdHVyZQ==", 92, 2.0) is None
    island.grab().save(str(pictures / "media.png"))

    island.show_page(island.focus)
    island.focus.toggle()
    assert island.focus.is_running()
    assert island.focus.start_button.accessibleName() == "Pause"
    island.focus.toggle()
    island.focus.reset()
    island.focus.length.group.button(4).click()
    assert island.focus.timer.duration == 3600 and island.focus.text() == "60:00"
    island.focus.timer.start()
    island.focus.timer.deadline = 0
    island.refresh()
    assert island.focus.ring.below == "Done" and not island.message.isHidden()
    QTest.qWait(SETTLED)
    check_fit(island)

    tasks = island.tasks
    island.show_page(tasks)
    for number in range(8):
        tasks.entry.setText(f"Reminder {number}")
        tasks.add()
    QTest.qWait(SETTLED)
    check_fit(island)
    row = tasks.list.rows[0]
    row.check.click()
    row.text.setText("Changed")
    row.text.left.emit()
    saved = Store(island.store.path).data["tasks"]
    assert len(saved) == 8 and saved[0] == {"text": "Changed", "done": True}
    assert tasks.title.text() == "7 reminders"
    row.remove.click()
    QTest.qWait(SETTLED)
    assert len(Store(island.store.path).data["tasks"]) == 7 and len(tasks.list.rows) == 7
    island.grab().save(str(pictures / "tasks.png"))


def files(island: Island, folder: Path, pictures: Path) -> None:
    sample = folder / "contoh berkas Ω.txt"
    sample.write_text("Only for this test.", encoding="utf-8")

    # Left half: LocalSend.
    enter = drag(QDragEnterEvent, island, [sample], 30)
    island.dragEnterEvent(enter)
    assert enter.isAccepted() and island.shape() == "drop"
    QTest.qWait(SETTLED)
    assert size_of(island) == (WIDTH, DROP_HEIGHT)
    island.dropEvent(drag(QDropEvent, island, [sample], 30))
    QTest.qWait(SETTLED)
    assert island.page is island.send and island.send.files == [str(sample.resolve())]
    check_fit(island)
    if not island.localsend:
        program = folder / "localsend_app.exe"
        program.touch()
        island.localsend = str(program)
        island.send.show_files()
    with patch("core.subprocess.Popen") as launch:
        island.send.send()
        assert launch.call_args.args[0] == [island.localsend, str(sample.resolve())]
    island.send.list.rows[0].remove.click()
    QTest.qWait(SETTLED)
    assert not island.send.files and not island.send.field.isHidden()

    # A drag that leaves again closes the choice.
    island.expand(False)
    QTest.qWait(SETTLED)
    island.dragEnterEvent(drag(QDragEnterEvent, island, [sample], 30))
    QTest.qWait(200)
    island.dragLeaveEvent(None)
    QTest.qWait(1400)
    assert size_of(island) == LINE, size_of(island)

    if island.convert is None:
        print("Sandzh Convert is not installed, so its page is not shown")
        return

    # Right half: a real conversion.
    page = island.convert
    island.dragEnterEvent(drag(QDragEnterEvent, island, [sample], 400))
    QTest.qWait(SETTLED)
    island.dropEvent(drag(QDropEvent, island, [sample], 400))
    wait_for(lambda: page.batches, 20)
    QTest.qWait(SETTLED)
    assert island.page is page and page.convert_button.isEnabled()
    check_fit(island)
    island.grab().save(str(pictures / "convert.png"))
    page.batches[0].choose("html" if "html" in page.batches[0]._notes else page.batches[0].target)
    page.convert_button.click()
    assert island.convert.is_converting
    island.expand(False)
    QTest.qWait(300)
    if page.is_converting:
        assert island.shape() == "pill" and island.live.scene().key == "convert"
    wait_for(lambda: not page.is_converting, 40)
    scene = island.live.scene()
    assert scene.is_urgent and [button.title for button in scene.buttons] == ["Show in folder", "Close"], scene.label
    QTest.qWait(SETTLED)
    island.grab().save(str(pictures / "ready.png"))
    end_event(island)
    assert size_of(island) == LINE
    assert page.outputs and all(Path(output).is_file() for output in page.outputs), page.status.text()
    assert sample.read_text(encoding="utf-8") == "Only for this test."
    island.expand(True)
    QTest.qWait(SETTLED)
    check_fit(island)
    island.grab().save(str(pictures / "converted.png"))
    page.clear()
    assert not page.files and not page.field.isHidden()


def wait_for(is_ready, seconds: float) -> None:
    end = time.monotonic() + seconds
    while not is_ready():
        assert time.monotonic() < end, "waited too long"
        QTest.qWait(50)


GROUPS = {"shapes": shapes, "pages": pages, "files": files}


def main() -> int:
    pictures = Path(sys.argv[1]).resolve()
    pictures.mkdir(parents=True, exist_ok=True)
    names = sys.argv[2:] or list(GROUPS)
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    failed = []

    def run() -> None:
        for name in names:
            with tempfile.TemporaryDirectory() as folder:
                island = Island(Store(Path(folder) / "settings.json"), smoke=True)
                island.set_option("glass", False)
                island.show()
                QTest.qWait(200)
                try:
                    GROUPS[name](island, Path(folder), pictures)
                    print(name, "passed")
                except Exception:
                    traceback.print_exc()
                    failed.append(name)
                finally:
                    island.quit()
                    island.close()
        app.quit()

    QTimer.singleShot(0, run)
    app.exec()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
