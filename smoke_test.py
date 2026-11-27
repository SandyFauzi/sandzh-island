"""Runs actual Qt widgets and Windows integrations without changing user settings."""
import json
import base64
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

from PyQt6.QtCore import QMimeData, QPointF, QUrl, Qt, QTimer
from PyQt6.QtGui import QDropEvent, QFontInfo
from PyQt6.QtWidgets import QApplication, QLabel
from PyQt6.QtTest import QTest

from app import Island, PAGE_HEIGHTS, interface_fonts
from island_widgets import album_cover
import native
from core import Store
from sensors import Nvidia


app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
temporary = tempfile.TemporaryDirectory()
island = Island(Store(Path(temporary.name) / "settings.json"), smoke=True)
island.show()
output = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).parent
output.mkdir(parents=True, exist_ok=True)
results = {}


def run():
    try:
        island.grab().save(str(output / "capsule.png"))
        assert island.height() == 8 and island.width() == 112
        island.expand(True)
        QTest.qWait(400)
        results["expanded_size"] = [island.width(), island.height()]
        assert island.width() == 456 and island.height() == PAGE_HEIGHTS[0], results
        results["font"] = QFontInfo(island.media_title.font()).family()
        assert results["font"] == interface_fonts()[1], results["font"]
        for widget in (island.timer_label, island.metrics["CPU"][0], island.desktop_clock):
            info = QFontInfo(widget.font())
            assert info.family() == results["font"] and not info.italic(), (info.family(), info.styleName())
        results["heading_style"] = QFontInfo(island.media_title.font()).styleName()
        assert not QFontInfo(island.media_title.font()).italic(), results["heading_style"]
        gpu = Nvidia()
        results["gpu"] = gpu.read()
        gpu.close()
        island.sensor_sample(results["gpu"])
        island.refresh()
        QTest.qWait(250)
        island.grab().save(str(output / "overview.png"))
        for name, (reading, dial) in island.metrics.items():
            reading.setText("100%")
            dial.setValue(100)
            app.processEvents()
            caption = dial.findChild(QLabel, "caption")
            assert reading.fontMetrics().horizontalAdvance("100%") <= reading.width(), name
            assert reading.height() >= reading.fontMetrics().height(), name
            assert reading.geometry().bottom() < caption.geometry().top(), name
        island.sensor_sample({"available": False})
        assert island.metrics["GPU"][0].text() == "—" and island.metrics["GPU"][1].value() == -1
        results["volume"] = island.audio.read()
        assert results["volume"] is None or 0 <= results["volume"][0] <= 100
        island.tabs.setCurrentIndex(2)
        QTest.qWait(350)
        assert island.height() == PAGE_HEIGHTS[2]
        island.toggle_focus()
        assert island.focus.deadline is not None
        island.toggle_focus()
        assert island.focus.deadline is None
        island.reset_focus()
        island.grab().save(str(output / "focus.png"))
        island.task_entry.setText("Smoke test task")
        island.add_task()
        assert Store(island.store.path).data["tasks"][0]["text"] == "Smoke test task"
        island.task_list.item(0).setCheckState(Qt.CheckState.Checked)
        assert Store(island.store.path).data["tasks"][0]["done"]
        island.task_list.setCurrentRow(0)
        island.remove_task()
        assert not Store(island.store.path).data["tasks"]
        assert island.tasks_empty.isHidden() is False
        sample = Path(temporary.name) / "contoh berkas Ω.txt"
        sample.write_text("Smoke test only; never transmitted.", encoding="utf-8")
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(sample))])
        drop = QDropEvent(QPointF(70, 100), Qt.DropAction.CopyAction, mime,
                          Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        island.dropEvent(drop)
        assert drop.isAccepted()
        assert island.files == [str(sample.resolve())]
        assert island.drop_target.isHidden() and not island.file_list.isHidden()
        assert island.tabs.currentIndex() == 3
        detected_localsend = island.localsend
        if not island.localsend:
            fake_exe = Path(temporary.name) / "localsend_app.exe"
            fake_exe.touch()
            island.localsend = str(fake_exe)
        with patch("core.subprocess.Popen") as launch:
            island.send_files()
            assert launch.call_args.args[0] == [island.localsend, str(sample.resolve())]
        island.transfer_status.setText("1 file ready. Choose a device in LocalSend.")
        island.toast_until = 0
        island.update_activity_header()
        QTest.qWait(300)
        island.grab().save(str(output / "transfer.png"))
        assert island.height() == PAGE_HEIGHTS[3]
        island.tabs.setCurrentIndex(1)
        QTest.qWait(350)
        assert island.height() == PAGE_HEIGHTS[1]
        ratio = island.devicePixelRatioF()
        assert native.window_size(island.winId()) == (round(island.width() * ratio), round(island.height() * ratio))
        island.grab().save(str(output / "media.png"))
        for control in island.media_buttons:
            assert control.height() == 56, (control.objectName(), control.geometry().getRect())
        island.media = {"title": "A long title with Unicode Ω " * 24, "artist": "Long artist " * 20,
                        "playing": True, "timeline": {"duration": 240, "position": 75,
                                                      "updated": time.time(), "rate": 1.0}}
        island.refresh()
        assert island.elapsed_label.text() == "1:15" and island.timeline.isVisible()
        assert island.media_title.text().endswith("…")
        assert island.media_title.toolTip() == island.media["title"]
        art = Path(temporary.name) / "cover.png"
        assert island.windowIcon().pixmap(64, 64).save(str(art))
        cover = album_cover(base64.b64encode(art.read_bytes()).decode("ascii"), 64, ratio)
        assert cover and cover.width() == round(64 * ratio)
        # Rapid reversals must settle at the final requested state and stop sensor work.
        island.expand(False)
        QTest.qWait(55)
        island.expand(True)
        QTest.qWait(55)
        island.expand(False)
        QTest.qWait(300)
        assert island.geometry() == island.target_rect(False)
        assert not island.sensor_worker.active
        island.expand(True)
        QTest.qWait(350)
        island.tabs.setCurrentIndex(4)
        QTest.qWait(350)
        assert island.height() == PAGE_HEIGHTS[4]
        island.grab().save(str(output / "tasks.png"))
        results["localsend"] = detected_localsend or None
        results["drop_handoff"] = "passed; launch mocked, no recipient contacted"
        results["screens"] = []
        for screen in QApplication.screens():
            island.set_screen(screen.name())
            assert screen.availableGeometry().contains(island.geometry())
            results["screens"].append({"name": screen.name(), "dpi": screen.logicalDotsPerInch(), "geometry": [screen.geometry().width(), screen.geometry().height()]})
        island.expand(False)
        QTest.qWait(300)
        assert island.height() == 8, island.height()
        ratio = island.devicePixelRatioF()
        assert native.window_size(island.winId()) == (round(112 * ratio), round(8 * ratio))
        assert not island.sensor_worker.active
        island.set_option("edge_bar", False)
        assert island.height() == 48
        island.toast_until = 0
        island.update_activity_header()
        assert island.header_symbol[0] == "wave"
        island.toggle_focus()
        assert island.header_symbol[0] == "timer" and island.clock_label.text() == island.timer_label.text()
        island.grab().save(str(output / "compact-focus.png"))
        island.toggle_focus()
        island.set_option("edge_bar", True)
        assert island.height() == 8
        results["status"] = "passed"
        print(json.dumps(results, ensure_ascii=False, indent=2))
        (output / "smoke-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        import traceback
        traceback.print_exc()
        results["status"] = "failed"
        app.exit(1)
        return
    finally:
        island.quit()


QTimer.singleShot(400, run)
exit_code = app.exec()
sys.exit(1 if results.get("status") == "failed" else exit_code)
