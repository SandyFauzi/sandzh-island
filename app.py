"""Sandzh Island: a small panel at the top edge of the screen."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from ctypes import wintypes
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

import psutil
from PyQt6.QtCore import QAbstractNativeEventFilter, QLockFile, QPoint, QPointF, QProcess, QRect, QRectF, QSize, QStandardPaths, Qt, QTimer
from PyQt6.QtGui import QColor, QCursor, QIcon, QPainterPath, QPen, QPixmap, QRegion
from PyQt6.QtWidgets import QAbstractButton, QAbstractSlider, QApplication, QColorDialog, QFileDialog, QLineEdit, QMessageBox, QSystemTrayIcon, QWidget

import icons
import look
import native
from converter import find_converter
from core import Store, find_localsend
from live import HEIGHT, Button, Live, Scene
from look import DARK as theme
from motion import Motion
from pages import ConvertPage, FocusPage, MediaPage, OverviewPage, SendPage, TasksPage
from pages.base import WIDTH
from parts import RoundButton, Shadow, TabBar, album_cover, painter_for
from sensors import SensorWorker

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))

LINE = (112, 8)
DROP_HEIGHT = 178
CORNER = 40
# Space between the pill and its bubble.
GAP = 7

_MESSAGE_SECONDS = 4
_NOTHING = {"title": "", "artist": "", "playing": False, "available": False}
_HOTKEY_HIDE = 0x5341
_HOTKEY_OPEN = 0x5342
_BAR_COLOURS = (("White", "#ffffff"), ("Mint", "#55e6a5"), ("Blue", "#80c7ff"), ("Amber", "#ffd166"),
                ("Pink", "#ff819b"), ("Lilac", "#c3abff"))


class Hotkeys(QAbstractNativeEventFilter):
    """Ctrl+Alt+D hides or shows the Island, Ctrl+Alt+Space opens it."""

    def __init__(self, island: "Island"):
        super().__init__()
        self._island = island

    def nativeEventFilter(self, event_type, message):
        if event_type not in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            return False, 0
        note = wintypes.MSG.from_address(int(message))
        if note.message != 0x312:
            return False, 0
        if note.wParam == _HOTKEY_HIDE:
            self._island.toggle_hidden()
        elif note.wParam == _HOTKEY_OPEN:
            self._island.pinned = True
            self._island.reveal()
        return True, 0


class DropChoice(QWidget):
    """Shown while files are dragged over the Island: which page gets them?
    The side under the files grows towards them."""

    _LEAN = 0.09

    def __init__(self, pages: List[QWidget]):
        super().__init__()
        self._pages = pages
        self._notes = {"Send": "to another device", "Convert": "to another format"}
        self.chosen = 0
        self._motion = Motion(self, self.update)
        for number in range(len(pages)):
            self._motion.add(f"size {number}", 1.0 if number == 0 else 0.0, 0.38, 0.62, 0.003)
        self.resize(WIDTH, DROP_HEIGHT)

    def point_at(self, x: float) -> None:
        chosen = min(len(self._pages) - 1, max(0, int(x * len(self._pages) / self.width())))
        if chosen == self.chosen:
            return
        self.chosen = chosen
        for number in range(len(self._pages)):
            self._motion.go(f"size {number}", 1.0 if number == chosen else 0.0)

    def page(self) -> QWidget:
        return self._pages[self.chosen]

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        gap = 10
        room = self.width() - gap * (len(self._pages) + 1)
        x = float(gap)
        for number, page in enumerate(self._pages):
            strength = self._motion[f"size {number}"]
            share = 1 / len(self._pages)
            if len(self._pages) > 1:
                share += self._LEAN * (2 * strength - 1)
            width = room * share
            area = QRectF(x, gap, width, self.height() - 2 * gap)
            x += width + gap
            painter.fillPath(look.smooth_rect(area, 30), blend(QColor(theme.tile), QColor(theme.accent), max(0.0, min(1.0, strength))))
            side = 36 + 10 * strength
            middle = area.y() + 56
            picture = icons.pixmap(page.symbol, theme.text, 48, 2.0)
            painter.drawPixmap(QRectF(area.center().x() - side / 2, middle - side / 2, side, side), picture, QRectF(picture.rect()))
            painter.setPen(QColor(theme.text))
            painter.setFont(look.font(16, look.MEDIUM))
            painter.drawText(QRectF(area.x(), middle + 29, width, 22), Qt.AlignmentFlag.AlignCenter, page.word)
            painter.setPen(QColor(theme.text if number == self.chosen else theme.soft))
            painter.setFont(look.font(12))
            painter.drawText(QRectF(area.x(), middle + 52, width, 18), Qt.AlignmentFlag.AlignCenter, self._notes[page.word])


class PageSlide(QWidget):
    """One page leaves to the side while the next one comes in."""

    _WAY = 46

    def __init__(self, parent: QWidget, on_end):
        super().__init__(parent)
        self._old: Optional[QPixmap] = None
        self._new: Optional[QPixmap] = None
        self._direction = 1
        self._on_end = on_end
        self._motion = Motion(self, self.update, self._end)
        self._motion.add("way", 1.0, 0.36, 0.9, 0.004)
        self.hide()

    def start(self, old: QPixmap, new: QPixmap, direction: int) -> None:
        self._old = old
        self._new = new
        self._direction = direction
        self._motion.springs["way"].jump(0.0)
        # As high as the higher page: the panel is still growing while the pages move.
        ratio = new.devicePixelRatio()
        self.setGeometry(0, 0, WIDTH, round(max(old.height(), new.height()) / ratio))
        self.show()
        self.raise_()
        self._motion.go("way", 1.0)

    def _end(self) -> None:
        self._old = None
        self._new = None
        self.hide()
        self._on_end()

    def paintEvent(self, _event) -> None:
        if self._old is None or self._new is None:
            return
        painter = painter_for(self)
        way = self._motion["way"]
        painter.setOpacity(max(0.0, 1 - 2.4 * way))
        painter.drawPixmap(QPointF(-self._direction * self._WAY * way, 0), self._old)
        painter.setOpacity(max(0.0, min(1.0, 1.5 * way - 0.3)))
        painter.drawPixmap(QPointF(self._direction * self._WAY * (1 - way), 0), self._new)


class Message(QWidget):
    """A short note over the title while the panel is open, so no button is covered."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._text = ""
        self.hide()

    def show_text(self, text: str) -> None:
        metrics = look.QFontMetrics(look.font(13, look.MEDIUM))
        self._text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, WIDTH - 146)
        self.resize(metrics.horizontalAdvance(self._text) + 34, 34)
        self.setAccessibleName(text)
        self.show()
        self.raise_()

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        painter.setPen(QPen(QColor(theme.pressed), 1))
        painter.setBrush(QColor(theme.hover))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 16.5, 16.5)
        painter.setPen(QColor(theme.text))
        painter.setFont(look.font(13, look.MEDIUM))
        painter.drawText(QRectF(self.rect()), Qt.AlignmentFlag.AlignCenter, self._text)


class Island(QWidget):
    """The window. It has four shapes: line, pill, open and drop.

    `body` is the black shape inside the window. A second activity floats
    beside it as a bubble, so the window can be wider than the body.
    """

    def __init__(self, store: Optional[Store] = None, smoke: bool = False):
        super().__init__(None, (
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint))
        self.smoke = smoke
        self.is_ready = False
        self.store = store or Store()
        self.pinned = self.store.data["pinned"]
        self.user_hidden = False
        self.fullscreen_hidden = False
        self.menu_open = False
        self.is_dragging = False
        self.is_open = False
        self.media = dict(_NOTHING)
        self.cover: Optional[QPixmap] = None
        self.audio = native.Volume()
        self.localsend = find_localsend(self.store.data["localsend"])
        self.downloads = native.downloads_folder()
        self.last_power: Optional[bool] = None
        self.last_volume = None
        self.message_ends = 0.0
        self.next_audio_try = 0.0
        self.body = QRectF(0, 0, *LINE)
        self.bubble = QRectF()
        self.glass_applied = False

        self.setWindowTitle("Sandzh Island")
        self.setWindowIcon(app_icon())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        QApplication.instance().setFont(look.font(13))
        self.setStyleSheet(look.stylesheet(theme))
        self.shadow = Shadow()
        self.bubble_shadow = Shadow()

        self.live = Live(self)
        self._build_motion()
        self._build_content()
        self._build_timers()
        self._build_tray()
        self._build_helpers()
        self._watch_screens()
        self._register_hotkeys()
        QApplication.clipboard().dataChanged.connect(self._clipboard_changed)

        self.is_ready = True
        self.reposition()
        self.refresh()
        if self.pinned:
            self.expand(True)

    # -------------------------------------------------------------- structure

    def _build_content(self) -> None:
        self.content = QWidget(self)
        self.viewport = QWidget(self.content)
        self.overview = OverviewPage(self)
        self.media_page = MediaPage(self)
        self.focus = FocusPage(self)
        self.send = SendPage(self)
        self.convert = ConvertPage(self) if find_converter() else None
        self.tasks = TasksPage(self)
        candidates = (self.overview, self.media_page, self.focus, self.send, self.convert, self.tasks)
        self.pages = [page for page in candidates if page is not None]
        for page in self.pages:
            page.setParent(self.viewport)
            page.setVisible(page is self.overview)
        self.page = self.overview
        self.slide = PageSlide(self.viewport, self._show_real_page)

        self.tab_bar = TabBar([(page.symbol, page.word) for page in self.pages])
        QApplication.instance().focusChanged.connect(self._focus_moved)
        self.tab_bar.setParent(self.content)
        self.tab_bar.chosen.connect(lambda number: self.show_page(self.pages[number]))
        self.pin_button = RoundButton("pin", "Keep open", lambda: self.set_pinned(not self.pinned), 30, 17, theme.tile)
        self.more_button = RoundButton("more", "Settings", self._open_menu_at_button, 30, 17, theme.tile)
        for button in (self.pin_button, self.more_button):
            button.setParent(self.content)
        self.message = Message(self.content)
        self.content.hide()

        self.drop_choice = DropChoice([page for page in (self.send, self.convert) if page is not None])
        self.drop_choice.setParent(self)
        self.drop_choice.hide()

    def _build_motion(self) -> None:
        self._picture: Optional[QPixmap] = None
        self._shape = "line"
        self._scene: Scene = self.live.clock()
        self._old_scene: Optional[Scene] = None
        self._second: Optional[Scene] = None
        self._is_touched = False
        self.motion = Motion(self, self._frame, self._settle)
        self.motion.add("width", LINE[0], rest=0.15)
        self.motion.add("height", LINE[1], rest=0.15)
        self.motion.add("top", 0, rest=0.15)
        # 0 closed, 1 open.
        self.motion.add("open", 0.0, 0.34, 1.0, 0.002)
        # 1 is the plain line at the edge.
        self.motion.add("line", 1.0, 0.20, 1.0, 0.002)
        # 0: the bubble is inside the pill, 1: it floats beside it.
        self.motion.add("apart", 0.0, 0.52, 0.66, 0.002)
        # 0 shows the scene before, 1 the present one.
        self.motion.add("swap", 1.0, 0.40, 0.78, 0.002)

    def _build_timers(self) -> None:
        self.hover_timer = self._timer(140, self._hovered, once=True)
        self.leave_timer = self._timer(650, self._try_collapse, once=True)
        self.drag_timer = self._timer(350, self._end_drag, once=True)
        self.sensor_timer = self._timer(10_000, self._ask_for_temperature)
        self.refresh_timer = self._timer(1000, self.refresh)
        self.download_timer = self._timer(15_000, self._count_downloads)
        self.event_timer = self._timer(100, self.show_activity, once=True)
        # The volume keys should answer at once.
        self.volume_timer = self._timer(80, self._read_volume)
        self.refresh_timer.start()
        self.download_timer.start()
        self.volume_timer.start()

    def _timer(self, interval: int, action, once: bool = False) -> QTimer:
        timer = QTimer(self)
        timer.setInterval(interval)
        timer.setSingleShot(once)
        timer.timeout.connect(action)
        return timer

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip("Sandzh Island (Ctrl+Alt+Space)")
        self.tray_menu = look.menu(self)
        self.tray_menu.addAction("Open Sandzh Island", self.reveal)
        self.tray_menu.addAction("Settings", self.open_menu)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction("Quit", self.quit)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._tray_clicked)
        if not self.smoke:
            self.tray.show()

    def _tray_clicked(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.reveal()

    def _build_helpers(self) -> None:
        self.media_process = QProcess(self)
        self.media_process.setProgram(str(ROOT / "MediaBridge.exe"))
        self.media_process.readyReadStandardOutput.connect(self._read_media)
        self.media_process.finished.connect(self._media_stopped)
        self._media_rest = b""
        self.sensor_worker = SensorWorker(self)
        self.sensor_worker.sample.connect(self._show_gpu)
        if not self.smoke:
            self.media_process.start()
            self.sensor_worker.start()

    def _watch_screens(self) -> None:
        self._screens = []
        self.screen_name = self.store.data["screen"]
        app = QApplication.instance()
        app.screenAdded.connect(self._screens_changed)
        app.screenRemoved.connect(self._screens_changed)
        self._screens_changed()

    def _screens_changed(self, *_) -> None:
        for screen in QApplication.screens():
            if screen not in self._screens:
                screen.availableGeometryChanged.connect(self.reposition)
        self._screens = QApplication.screens()
        self.reposition()

    def _register_hotkeys(self) -> None:
        self._hotkeys = Hotkeys(self)
        QApplication.instance().installNativeEventFilter(self._hotkeys)
        self._registered = []
        if self.smoke:
            return
        for identifier, key in ((_HOTKEY_HIDE, 0x44), (_HOTKEY_OPEN, 0x20)):
            if native.user32.RegisterHotKey(None, identifier, 0x4003, key):
                self._registered.append(identifier)
        if len(self._registered) < 2:
            self.notify("A shortcut is used by another program", "warning")

    # ------------------------------------------------------------------ shape

    def shape(self) -> str:
        if self.is_dragging:
            return "drop"
        if self.is_open:
            return "open"
        scene = self.live.scene()
        if not self.store.data["edge_bar"]:
            return "pill"
        is_welcome = scene.is_live and (self.store.data["activities"] or scene.is_urgent)
        return "pill" if is_welcome else "line"

    def screen_target(self):
        for screen in QApplication.screens():
            if screen.name() == self.screen_name:
                return screen
        return QApplication.primaryScreen()

    def target_size(self, shape: Optional[str] = None) -> Tuple[int, int]:
        shape = shape or self.shape()
        if shape == "line":
            return LINE
        if shape == "drop":
            return WIDTH, DROP_HEIGHT
        if shape == "open":
            height = self.page.wanted_height() + TabBar.HEIGHT
            return WIDTH, min(height, self.screen_target().availableGeometry().height())
        scene = self.live.scene()
        # Even numbers, so the pill rests exactly on the pixels.
        return 2 * round(scene.width / 2), round(scene.height)

    def target_rect(self) -> QRect:
        """Where the body rests, in the coordinates of the screen."""
        shape = self.shape()
        width, height = self.target_size(shape)
        area = self.screen_target().availableGeometry()
        return QRect(area.x() + (area.width() - width) // 2, self._target_top(shape, height), width, height)

    def _target_top(self, shape: str, height: int) -> int:
        area = self.screen_target().availableGeometry()
        if shape == "line":
            return area.top()
        return min(area.top() + self.store.data["offset"], area.bottom() - height + 1)

    def expand(self, is_open: bool) -> None:
        if is_open == self.is_open:
            return
        self.is_open = is_open
        self._is_touched = False
        self._sensors_changed()
        if is_open:
            self.overview.wake()
            self.refresh()
            self._count_downloads()
        else:
            self.message.hide()
        self._follow()

    def _follow(self) -> None:
        """Gives the springs their goals for the present state."""
        shape = self.shape()
        self._follow_scene(shape)
        width, height = self.target_size(shape)
        top = self._target_top(shape, height)
        if self._is_touched and shape == "pill":
            # It leans towards the pointer before it opens.
            width += 14
            height += 4
        is_large = shape in ("open", "drop")
        was_large = self._shape in ("open", "drop")
        if shape != self._shape:
            self._change_pictures(shape)
        if is_large and not was_large:
            timing = ((0.40, 0.70), (0.50, 0.68))
        elif was_large and not is_large:
            timing = ((0.40, 0.72), (0.34, 0.84))
        elif is_large:
            timing = ((0.40, 0.80), (0.42, 0.78))
        else:
            # Width and height arrive at different times: the drop stretches, then settles.
            timing = ((0.44, 0.60), (0.36, 0.64))
        self._shape = shape
        self.motion.go("width", width, *timing[0])
        self.motion.go("height", height, *timing[1])
        self.motion.go("top", top, 0.40, 0.80)
        self.motion.go("open", 1.0 if is_large else 0.0, 0.34 if is_large else 0.20)
        self.motion.go("line", 1.0 if shape == "line" else 0.0)
        self._watch_sound()

    def _follow_scene(self, shape: str) -> None:
        scene = self.live.scene()
        if scene.key != self._scene.key:
            self._old_scene = self._scene
            self.motion.springs["swap"].jump(0.0)
            self.motion.go("swap", 1.0)
        self._scene = scene
        second = self.live.second() if shape == "pill" else None
        if second is not None:
            self._second = second
        self.motion.go("apart", 1.0 if second is not None else 0.0)

    def _change_pictures(self, shape: str) -> None:
        """A picture stands in for the controls while the window moves."""
        is_large = shape in ("open", "drop")
        if is_large:
            self._picture = self._take_picture(shape)
        elif self._shape in ("open", "drop"):
            self._picture = self._take_picture(self._shape)
        self.content.hide()
        self.drop_choice.hide()
        if is_large and self._shape in ("open", "drop"):
            self.motion.springs["open"].value = min(self.motion["open"], 0.55)

    def _take_picture(self, shape: str) -> QPixmap:
        if shape == "drop":
            return self._picture_of(self.drop_choice)
        self._place_content(WIDTH, self.target_size("open")[1])
        return self._picture_of(self.content)

    def _picture_of(self, widget: QWidget, size: Optional[QSize] = None) -> QPixmap:
        ratio = self.devicePixelRatioF()
        picture = QPixmap((size or widget.size()) * ratio)
        picture.setDevicePixelRatio(ratio)
        picture.fill(Qt.GlobalColor.transparent)
        widget.render(picture, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
        return picture

    def _frame(self) -> None:
        """Puts window, body and bubble where the springs are now."""
        if not self.is_ready:
            return
        screen = self.screen_target()
        area = screen.availableGeometry()
        width = max(24.0, self.motion["width"])
        height = max(4.0, self.motion["height"])
        top = max(float(screen.geometry().top()), self.motion["top"])
        body = QRectF(area.x() + (area.width() - width) / 2, top, width, height)
        bubble = self._bubble_beside(body)
        window = body.united(bubble).toAlignedRect() if not bubble.isEmpty() else body.toAlignedRect()
        self.body = body.translated(-window.x(), -window.y())
        self.bubble = bubble.translated(-window.x(), -window.y()) if not bubble.isEmpty() else QRectF()
        if window != self.geometry():
            self.setGeometry(window)
        self._place_content(WIDTH, round(height))
        self._move_shadow()
        if self._shape in ("open", "drop") and self.motion["open"] >= 0.985:
            self._show_real()
        if self.store.data["glass"]:
            self._cut_window()
        self.update()

    def _bubble_beside(self, body: QRectF) -> QRectF:
        apart = self.motion["apart"]
        if apart < 0.02 or self._second is None:
            return QRectF()
        side = HEIGHT * max(0.4, min(1.1, 0.55 + 0.45 * apart))
        x = body.right() - HEIGHT + apart * (HEIGHT + GAP) + (HEIGHT - side) / 2
        middle = body.top() + min(body.height(), HEIGHT) / 2
        return QRectF(x, middle - side / 2, side, side)

    def _show_real(self) -> None:
        """Puts the working controls in the place of their picture."""
        wanted = self.content if self._shape == "open" else self.drop_choice
        if wanted.isHidden():
            wanted.show()
            self._picture = None

    def _settle(self) -> None:
        self._picture = None
        self._old_scene = None
        if self.motion["apart"] < 0.02:
            self._second = None
        self._apply_material()

    def reposition(self, *_) -> None:
        """Takes the wanted shape at once."""
        if not self.is_ready:
            return
        self._follow()
        self.motion.finish()

    def knock(self, width: float, height: float) -> None:
        """A short push from inside. It shows that something has happened."""
        if self.is_ready and self.shape() == "pill":
            self.motion.push("width", width)
            self.motion.push("height", height)

    def _place_content(self, width: int, height: int) -> None:
        left = round(self.body.center().x() - WIDTH / 2)
        top = round(self.body.top())
        self.content.setGeometry(left, top, WIDTH, height)
        self.viewport.setGeometry(0, 0, WIDTH, max(0, height - TabBar.HEIGHT))
        self.page.setGeometry(0, 0, WIDTH, self.page.wanted_height())
        self.tab_bar.setGeometry(0, height - TabBar.HEIGHT, WIDTH, TabBar.HEIGHT)
        self.pin_button.move(WIDTH - 16 - 30 - 8 - 30, 16)
        self.more_button.move(WIDTH - 16 - 30, 16)
        self.message.move(14, 14)
        self.drop_choice.move(left, top)

    def fit_page(self) -> None:
        """A page calls this when its height may have changed."""
        self._fit()
        # Qt tells the outer layouts about new rows one round later.
        look.later(self._fit)

    def _fit(self) -> None:
        if not self.is_ready or not self.is_open:
            return
        if self.target_size() != (self.motion.springs["width"].goal, self.motion.springs["height"].goal):
            self._follow()
        elif not self.motion.is_moving():
            self._place_content(WIDTH, round(self.body.height()))

    def show_page(self, page: QWidget) -> None:
        if page is self.page:
            return
        old = self.page
        is_seen = self.is_open and self.content.isVisible() and look.moves()
        old_picture = self._picture_of(old) if is_seen else None
        old.hide()
        self.page = page
        self.tab_bar.select(self.pages.index(page))
        self.overview.wake()
        self._sensors_changed()
        self.refresh()
        self._count_downloads()
        page.setGeometry(0, 0, WIDTH, page.wanted_height())
        if is_seen:
            direction = 1 if self.pages.index(page) > self.pages.index(old) else -1
            self.slide.start(old_picture, self._picture_of(page), direction)
        else:
            page.show()
        if self.is_ready:
            self._follow()

    def _show_real_page(self) -> None:
        self.page.show()
        self.page.raise_()
        self.fit_page()

    # ---------------------------------------------------------------- drawing

    def radius(self) -> float:
        largest = 42 + (CORNER - 42) * self.motion["open"]
        return min(self.body.height() / 2, largest)

    def _cut_window(self) -> None:
        shapes = [(self.body.x(), self.body.y(), self.body.width(), self.body.height(), self.radius())]
        if not self.bubble.isEmpty():
            shapes.append((self.bubble.x(), self.bubble.y(), self.bubble.width(), self.bubble.height(), self.bubble.width() / 2))
        native.round_window(self.winId(), shapes, self.devicePixelRatioF())

    def _move_shadow(self) -> None:
        is_wanted = self.is_ready and self.isVisible() and self.motion["line"] < 0.5
        corner = self.geometry().topLeft()
        bodies = ((self.shadow, self.body, self.radius()), (self.bubble_shadow, self.bubble, self.bubble.width() / 2))
        for shadow, body, radius in bodies:
            is_shown = is_wanted and not body.isEmpty() and (shadow is self.shadow or self.motion["apart"] > 0.75)
            if is_shown:
                shadow.follow(body.toRect().translated(corner), radius)
            if is_shown != shadow.isVisible():
                shadow.setVisible(is_shown)
                if is_shown:
                    native.place_below(shadow.winId(), self.winId())

    def _outline(self) -> QPainterPath:
        """Body and bubble. While they part, a neck holds them together like a drop of water."""
        outline = look.smooth_rect(self.body.adjusted(0.5, 0.5, -0.5, -0.5), self.radius())
        if self.bubble.isEmpty():
            return outline
        circle = QPainterPath()
        circle.addEllipse(self.bubble.adjusted(0.5, 0.5, -0.5, -0.5))
        outline = outline.united(circle)
        radius = min(self.body.height(), HEIGHT) / 2 - 0.5
        end = QPointF(self.body.right() - radius - 0.5, self.bubble.center().y())
        strength = max(0.0, 1 - self.motion["apart"]) ** 0.5
        neck = look.neck(end, radius, self.bubble.center(), self.bubble.width() / 2 - 0.5, strength)
        return outline if neck.isEmpty() else outline.united(neck)

    def paintEvent(self, _event) -> None:
        painter = painter_for(self)
        line = max(0.0, min(1.0, self.motion["line"]))
        if line >= 1 and self._shape == "line" and not self.motion.is_moving():
            # Almost invisible, but the mouse finds it, also in the first row of the screen.
            painter.fillRect(self.rect(), QColor(0, 0, 0, 1))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(look.mixed(self.store.data["bar_color"], 0.9))
            painter.drawRoundedRect(QRectF(0, 1, self.width(), 5), 2.5, 2.5)
            return

        outline = self._outline()
        ground = QColor(theme.ground)
        if self.store.data["glass"]:
            ground.setAlphaF(0.80)
        # The color of the line is gone before the shape gets large, so nothing flashes.
        tint = max(0.0, 1 - 5 * (1 - line))
        painter.fillPath(outline, blend(ground, QColor(self.store.data["bar_color"]), tint))
        painter.setPen(QPen(look.mixed("#ffffff", 0.11 * (1 - line)), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(outline)

        opened = max(0.0, min(1.0, self.motion["open"]))
        closed = max(0.0, 1 - 3.2 * opened) * max(0.0, 1 - 1.6 * line)
        if closed > 0:
            painter.save()
            painter.setClipPath(outline)
            self._draw_scenes(painter, closed)
            painter.restore()
        if self._picture is not None:
            painter.setClipPath(outline)
            painter.setOpacity(max(0.0, min(1.0, (opened - 0.28) / 0.6)))
            scale = 0.84 + 0.16 * opened
            painter.translate(self.body.center().x(), self.body.top())
            painter.scale(scale, scale)
            painter.drawPixmap(QPointF(-WIDTH / 2, 0), self._picture)

    def _draw_scenes(self, painter, strength: float) -> None:
        swap = self.motion["swap"]
        if self._old_scene is not None and swap < 0.5:
            self._draw_scene(painter, self._old_scene.draw, self.body, strength * (1 - 2 * swap), 1 - 0.3 * swap)
        self._draw_scene(painter, self._scene.draw, self.body, strength * max(0.0, min(1.0, 1.7 * swap - 0.5)), 0.70 + 0.30 * swap)
        if self._second is not None and not self.bubble.isEmpty():
            apart = max(0.0, min(1.0, self.motion["apart"]))
            self._draw_scene(painter, self._second.draw_small, self.bubble, strength * max(0.0, 2 * apart - 1), 1.0)

    @staticmethod
    def _draw_scene(painter, draw, area: QRectF, strength: float, scale: float) -> None:
        if strength <= 0:
            return
        painter.save()
        painter.setOpacity(strength)
        if scale != 1.0:
            painter.translate(area.center())
            painter.scale(scale, scale)
            painter.translate(-area.center())
        draw(painter, area)
        painter.restore()

    # ----------------------------------------------------------------- events

    def show_activity(self) -> None:
        """Something in the closed Island may have changed."""
        if not self.is_ready:
            return
        scene = self.live.scene()
        self.setAccessibleDescription(scene.label)
        event = self.live.event()
        if event is not None:
            self.event_timer.start(self.live.time_left())
        if self.is_open or self.is_dragging:
            self._watch_sound()
            return
        self._follow()
        self.update()

    def notify(self, text: str, symbol: str = "") -> None:
        """A short note: over the title of the open panel, or in the pill."""
        text = " ".join(text.split())
        if self.is_ready and self.is_open:
            self.message_ends = time.monotonic() + _MESSAGE_SECONDS
            self.message.show_text(text)
        elif self.is_ready:
            self.live.message(text, symbol)

    def conversion_ended(self, title: str, note: str, has_files: bool, has_errors: bool) -> None:
        if self.is_open:
            if self.page is not self.convert:
                self.notify(title)
            return
        buttons = [Button("close", "Close", theme.soft, self.live.dismiss)]
        if has_files:
            buttons.insert(0, Button("folder", "Show in folder", theme.link, self.convert.show_folder))
        symbol = "warning" if has_errors else "check"
        self.live.alert(title, note, symbol, theme.orange if has_errors else theme.green, tuple(buttons), "Convert")

    def _focus_ended(self) -> None:
        if self.is_open:
            self.notify("Focus is over. Time for a break.")
            return
        buttons = (Button("play", "Start again", theme.green, self.focus.start_again), Button("close", "Close", theme.soft, self.live.dismiss))
        self.live.alert("Focus is over", "Time for a break.", "timer", theme.orange, buttons, "Focus")

    def audio_level(self) -> float:
        return self.audio.level()

    def sound_moved(self) -> None:
        if self.is_open:
            self.media_page.wave.update()
        else:
            self.update()

    def _watch_sound(self) -> None:
        """The bars only listen while somebody can see them."""
        is_playing = bool(self.media.get("playing")) and self.is_shown()
        is_seen = self.page is self.media_page if self.is_open else self.shape() == "pill"
        self.live.levels.listen(is_playing and is_seen)

    def _apply_material(self) -> None:
        """Glass is the blur of Windows behind the panel. It is off unless it was chosen."""
        is_wanted = self.store.data["glass"] and self.shape() != "line"
        if is_wanted or self.glass_applied:
            self.glass_applied = native.glass_effect(self.winId(), is_wanted) and is_wanted
        if self.store.data["glass"]:
            self._cut_window()
        else:
            native.free_window(self.winId())

    # ------------------------------------------------------------------ mouse

    def enterEvent(self, event) -> None:
        self.leave_timer.stop()
        self.hover_timer.start()
        self._is_touched = True
        if self.shape() == "pill":
            self._follow()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.hover_timer.stop()
        self.leave_timer.start()
        self._is_touched = False
        if self.shape() == "pill":
            self._follow()
        super().leaveEvent(event)

    def _hovered(self) -> None:
        if self.is_open or self.live.scene().buttons:
            # The buttons of an alert must stay where they are.
            return
        self._open_scene(self.live.scene())
        # The line is at the edge and the panel below it, so the mouse may be outside now.
        self.leave_timer.start()

    def _open_scene(self, scene: Scene) -> None:
        """Opens the page that belongs to what the pill shows."""
        if self.shape() == "pill" and scene.is_live:
            for page in self.pages:
                if page.word == scene.page:
                    self.show_page(page)
        self.expand(True)

    def _is_near(self) -> bool:
        """On the panel, or between the panel and the edge of the screen."""
        area = self.target_rect()
        area.setTop(self.screen_target().geometry().top())
        return area.contains(QCursor.pos())

    def _try_collapse(self) -> None:
        if self.pinned or not self.is_open:
            return
        is_writing = isinstance(QApplication.focusWidget(), QLineEdit) and self.isActiveWindow()
        is_busy = self.menu_open or is_writing or QApplication.activePopupWidget() is not None
        if self._is_near() or is_busy:
            if not self.underMouse():
                self.leave_timer.start()
            return
        self.expand(False)

    def _button_at(self, place: QPointF) -> Optional[Button]:
        if self.is_open:
            return None
        for button in self.live.scene().buttons:
            if button.place.contains(place):
                return button
        return None

    def mouseMoveEvent(self, event) -> None:
        is_on_button = self._button_at(event.position()) is not None
        self.setCursor(Qt.CursorShape.PointingHandCursor if is_on_button else Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.open_menu()
        elif event.button() == Qt.MouseButton.LeftButton:
            self._press(event.position())
        super().mousePressEvent(event)

    def _press(self, place: QPointF) -> None:
        button = self._button_at(place)
        if button is not None:
            self.live.dismiss()
            button.action()
        elif self.is_open:
            if place.y() < 48:
                self.set_pinned(not self.pinned)
        else:
            is_bubble = self._second is not None and self.bubble.contains(place)
            self._open_scene(self._second if is_bubble else self.live.scene())
            self.set_pinned(True)

    @staticmethod
    def _focus_moved(_old: Optional[QWidget], now: Optional[QWidget]) -> None:
        """Qt hands the focus on when its button goes away. Only a key may show the ring."""
        is_control = isinstance(now, (QAbstractButton, QAbstractSlider))
        if is_control and not native.focus_key_down():
            now.clearFocus()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.set_pinned(False)
            self.clearFocus()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------ files

    @staticmethod
    def _files_of(event) -> List[str]:
        return [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]

    def dragEnterEvent(self, event) -> None:
        if not self._files_of(event):
            return
        event.acceptProposedAction()
        self.drag_timer.stop()
        self.leave_timer.stop()
        self.hover_timer.stop()
        if not self.is_dragging:
            self.is_dragging = True
            self._follow()
        self._point_at(event)

    def dragMoveEvent(self, event) -> None:
        event.acceptProposedAction()
        self._point_at(event)

    def _point_at(self, event) -> None:
        self.drop_choice.point_at(event.position().x() - self.body.center().x() + WIDTH / 2)

    def dragLeaveEvent(self, _event) -> None:
        self.drag_timer.start()

    def _end_drag(self) -> None:
        if not self.is_dragging:
            return
        if self._is_near() and QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            self.drag_timer.start()
            return
        self.is_dragging = False
        self._follow()
        self.leave_timer.start()

    def dropEvent(self, event) -> None:
        self._point_at(event)
        event.acceptProposedAction()
        files = self._files_of(event)
        page = self.drop_choice.page()
        self.drag_timer.stop()
        self.is_dragging = False
        self.show_page(page)
        page.add(files)
        self.is_open = True
        self._sensors_changed()
        self._follow()
        # It swallows the files.
        self.motion.push("width", -900)
        self.motion.push("height", 700)

    # ---------------------------------------------------------------- content

    def refresh(self) -> None:
        if not self.is_ready:
            return
        self.overview.show_time(datetime.now())
        self._read_battery()
        self._watch_timer()
        if self.is_shown() and self.is_open:
            self.page.refresh()
            if self.page is self.media_page:
                self.media_page.show_media(self.media)
            self.fit_page()
        if time.monotonic() >= self.message_ends and not self.message.isHidden():
            self.message.hide()
        self.show_activity()
        self._watch_fullscreen()
        self.refresh_timer.start(self._next_second())

    def _next_second(self) -> int:
        """Milliseconds until the running timer shows its next second, so it never skips one."""
        if not self.focus.is_running():
            return 1000
        wait = round(1000 * (self.focus.timer.seconds_exactly() % 1)) + 12
        return wait if wait > 200 else wait + 1000

    def is_shown(self) -> bool:
        return self.isVisible() and not self.user_hidden and not self.fullscreen_hidden

    def _read_battery(self) -> None:
        battery = psutil.sensors_battery()
        self.overview.show_battery(battery)
        if battery is None:
            return
        if self.last_power is not None and self.last_power != battery.power_plugged:
            self.live.power(battery.percent, battery.power_plugged)
        self.last_power = battery.power_plugged

    def _watch_timer(self) -> None:
        if self.focus.timer.completed():
            self._focus_ended()
            if not self.smoke:
                self.tray.showMessage("Focus is over", "Time for a break.", app_icon())
                QApplication.beep()
        self.focus.show_timer()

    def _read_volume(self) -> None:
        if time.monotonic() > self.next_audio_try:
            # Windows may play on another device by now, for example on headphones.
            self.next_audio_try = time.monotonic() + 5
            self.audio.close()
            self.audio = native.Volume()
        volume = self.audio.read()
        self.media_page.show_volume(volume)
        if volume is None:
            return
        has_changed = self.last_volume is not None and volume != self.last_volume
        if has_changed and not self.is_open:
            self.live.volume(*volume)
        self.last_volume = volume

    def _watch_fullscreen(self) -> None:
        if self.smoke:
            return
        is_hidden = self.store.data["fullscreen_hide"] and native.fullscreen_on(native.native_monitor(self.winId()))
        if is_hidden != self.fullscreen_hidden:
            self.fullscreen_hidden = is_hidden
            self.setVisible(not is_hidden and not self.user_hidden)

    def _media_stopped(self, *_) -> None:
        self.media = dict(_NOTHING)
        self._show_cover(None)

    def _read_media(self) -> None:
        self._media_rest += bytes(self.media_process.readAllStandardOutput())
        while b"\n" in self._media_rest:
            line, self._media_rest = self._media_rest.split(b"\n", 1)
            try:
                value = json.loads(line.decode("utf-8-sig"))
            except (ValueError, UnicodeError):
                continue
            if isinstance(value, dict):
                self._take_media(value)

    def _take_media(self, value: dict) -> None:
        kind = value.get("type")
        if kind == "cpu_temperature":
            self.overview.cpu_temperature = value.get("value")
            return
        if kind == "playback":
            self.media.update(playing=value.get("playing", False), timeline=value.get("timeline"))
        else:
            self._show_cover(album_cover(value.pop("artwork", None), 92, 2.0))
            self.media = value
        self.media_page.show_media(self.media)
        if self.media.get("playing"):
            self.live.song(self.media.get("title") or "", self.media.get("artist") or "")
        self.show_activity()

    def _show_cover(self, cover: Optional[QPixmap]) -> None:
        self.cover = cover
        self.live.cover_changed()
        self.media_page.show_cover(cover)

    def _sensors_changed(self) -> None:
        """The sensors only work while somebody looks at them."""
        if not self.is_ready:
            return
        is_active = self.is_open and self.page is self.overview and self.is_shown()
        self.sensor_worker.set_active(is_active)
        if is_active:
            self.sensor_timer.start()
            self._ask_for_temperature()
        else:
            self.sensor_timer.stop()

    def _ask_for_temperature(self) -> None:
        if self.media_process.state() == QProcess.ProcessState.Running:
            self.media_process.write(b"sensors\n")

    def _show_gpu(self, data: dict) -> None:
        self.overview.gpu = data
        self.overview.show_sensors()

    def _count_downloads(self) -> None:
        if not self.is_open or self.page is not self.overview or not self.is_shown():
            return
        try:
            count = sum(1 for file in self.downloads.iterdir() if file.suffix.lower() in (".crdownload", ".part", ".download"))
        except OSError:
            count = 0
        self.overview.show_downloads(count)

    def _clipboard_changed(self) -> None:
        if not self.store.data["clipboard"]:
            return
        data = QApplication.clipboard().mimeData()
        if data is None:
            return
        if data.hasUrls():
            count = len(data.urls())
            self._show_copied("1 file copied" if count == 1 else f"{count} files copied", "document")
        elif data.hasText() and data.text().strip():
            self._show_copied(data.text()[:180], "check")
        elif data.hasImage():
            self._show_copied("Picture copied", "picture")

    def _show_copied(self, text: str, symbol: str) -> None:
        """Shorter than other notes, because it happens all the time."""
        if self.is_open:
            self.notify(text)
        else:
            self.live.message(" ".join(text.split()), symbol, seconds=1.8)

    def open_path(self, path: Path) -> None:
        try:
            os.startfile(str(path))
        except OSError:
            self.notify(f"{path} cannot be opened", "warning")

    # ----------------------------------------------------------- show and hide

    def reveal(self) -> None:
        self.user_hidden = False
        self.show()
        self._show_pin()
        self.expand(True)
        self.activateWindow()

    def toggle_hidden(self) -> None:
        self.user_hidden = not self.user_hidden
        self.setVisible(not self.user_hidden and not self.fullscreen_hidden)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        look.later(self._sensors_changed)
        look.later(self._move_shadow)
        look.later(self._watch_sound)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._sensors_changed()
        self._move_shadow()
        self._watch_sound()

    # --------------------------------------------------------------- settings

    @contextmanager
    def staying_open(self):
        """The panel does not close while another window asks something."""
        self.menu_open = True
        try:
            yield
        finally:
            self.menu_open = False
            self.leave_timer.start()

    def save(self) -> None:
        try:
            self.store.save()
        except OSError:
            self.notify("The settings could not be saved", "warning")

    def _open_menu_at_button(self) -> None:
        button = self.more_button
        self.open_menu(button.mapToGlobal(QPoint(0, button.height() + 6)))

    def open_menu(self, place: Optional[QPoint] = None) -> None:
        with self.staying_open():
            self._make_menu().exec(place or QCursor.pos())

    def _make_menu(self):
        menu = look.menu(self)
        self._add_switch(menu, "Keep Open", self.pinned, self.set_pinned)
        screens = look.menu(menu)
        screens.setTitle("Screen")
        for screen in QApplication.screens():
            size = screen.geometry()
            title = f"{screen.name()} ({size.width()} × {size.height()})"
            self._add_switch(screens, title, screen is self.screen_target(), lambda _on, name=screen.name(): self.set_screen(name))
        menu.addMenu(screens)
        distances = look.menu(menu)
        distances.setTitle("Distance from Top")
        for offset in (0, 14, 32, 64):
            self._add_switch(distances, f"{offset} px", offset == self.store.data["offset"], lambda _on, offset=offset: self.set_offset(offset))
        menu.addMenu(distances)
        menu.addSeparator()
        for key, title in (("edge_bar", "Collapse to a Line"), ("activities", "Show Live Activities"), ("glass", "Blurred Background"),
                           ("fullscreen_hide", "Hide in Full Screen"), ("clipboard", "Show Copied Text")):
            self._add_switch(menu, title, self.store.data[key], lambda on, key=key: self.set_option(key, on))
        colours = look.menu(menu)
        colours.setTitle("Color of the Line")
        for title, colour in _BAR_COLOURS:
            self._add_switch(colours, title, colour == self.store.data["bar_color"].lower(), lambda _on, colour=colour: self.set_bar_colour(colour))
        colours.addAction("Other…", self._choose_bar_colour)
        menu.addMenu(colours)
        self._add_switch(menu, "Start with Windows", native.startup_enabled(), self._set_startup)
        menu.addSeparator()
        menu.addAction("Open LocalSend", self._open_localsend)
        menu.addAction("Choose LocalSend…", self._choose_localsend)
        if self.convert is not None:
            menu.addAction("Open Sandzh Convert", lambda: self.convert.converter.open_window([]))
        menu.addAction("Show Program Folder", self._open_program_folder)
        menu.addSeparator()
        menu.addAction("Hide (Ctrl+Alt+D)", self.toggle_hidden)
        menu.addAction("Quit", self.quit)
        return menu

    @staticmethod
    def _add_switch(menu, title: str, is_on: bool, action) -> None:
        entry = menu.addAction(title)
        entry.setCheckable(True)
        entry.setChecked(is_on)
        entry.triggered.connect(action)

    def _show_pin(self) -> None:
        self.pin_button.show_symbol("pinned" if self.pinned else "pin", "Close automatically" if self.pinned else "Keep open")

    def set_pinned(self, is_pinned: bool) -> None:
        self.pinned = is_pinned
        self.store.data["pinned"] = is_pinned
        self.save()
        self._show_pin()
        self.expand(is_pinned)

    def set_screen(self, name: str) -> None:
        self.screen_name = name
        self.store.data["screen"] = name
        self.save()
        self.reposition()

    def set_offset(self, offset: int) -> None:
        self.store.data["offset"] = offset
        self.save()
        self.reposition()

    def set_option(self, key: str, value: bool) -> None:
        self.store.data[key] = value
        if key == "clipboard" and not value:
            self.live.dismiss()
            self.message.hide()
        self.save()
        if key == "glass":
            self.reposition()
        else:
            self._follow()

    def set_bar_colour(self, colour: str) -> None:
        self.store.data["bar_color"] = QColor(colour).name()
        self.save()
        self.update()

    def _choose_bar_colour(self) -> None:
        with self.staying_open():
            colour = QColorDialog.getColor(QColor(self.store.data["bar_color"]), None, "Color of the Line")
        if colour.isValid():
            self.set_bar_colour(colour.name())

    def _set_startup(self, is_on: bool) -> None:
        program = sys.executable
        source = None
        if not getattr(sys, "frozen", False):
            source = str(Path(__file__).resolve())
            program = str(Path(program).with_name("pythonw.exe"))
        try:
            native.set_startup(is_on, native.startup_command(program, source))
        except OSError:
            self.notify("Windows did not allow the change", "warning")

    def _choose_localsend(self) -> None:
        folder = str(Path(self.localsend).parent) if self.localsend else os.environ.get("PROGRAMFILES", "C:/Program Files")
        with self.staying_open():
            path, _ = QFileDialog.getOpenFileName(self, "Choose localsend_app.exe", folder, "Programs (*.exe)")
        if path:
            self.localsend = path
            self.store.data["localsend"] = path
            self.save()
            self.send.show_files()

    def _open_localsend(self) -> None:
        if not self.localsend:
            self._choose_localsend()
            return
        try:
            subprocess.Popen([self.localsend], cwd=str(Path(self.localsend).parent), creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.notify("LocalSend cannot be opened", "warning")

    def _open_program_folder(self) -> None:
        program = sys.executable if getattr(sys, "frozen", False) else __file__
        self.open_path(Path(program).resolve().parent)

    def quit(self) -> None:
        for timer in (self.refresh_timer, self.download_timer, self.sensor_timer, self.leave_timer, self.hover_timer, self.event_timer, self.volume_timer):
            timer.stop()
        self.live.levels.listen(False)
        if self.convert is not None:
            self.convert.converter.stop()
        self.sensor_worker.stop()
        self.media_process.kill()
        self.media_process.waitForFinished(1500)
        for identifier in self._registered:
            native.user32.UnregisterHotKey(None, identifier)
        QApplication.instance().removeNativeEventFilter(self._hotkeys)
        self.audio.close()
        self.tray.hide()
        self.shadow.close()
        self.bubble_shadow.close()
        QApplication.quit()


def blend(first: QColor, second: QColor, share: float) -> QColor:
    """`share` 0 gives the first color, 1 the second."""
    values = []
    for one, other in zip(first.getRgbF(), second.getRgbF()):
        values.append(one + (other - one) * share)
    return QColor.fromRgbF(*values)


def app_icon() -> QIcon:
    return QIcon(str(ROOT / "app.ico"))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Sandzh Island")
    app.setOrganizationName("Sandzh")
    app.setQuitOnLastWindowClosed(False)

    folder = None
    if "--self-check" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--self-check") + 1]).resolve()
        folder.mkdir(parents=True, exist_ok=True)

    temp = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.TempLocation)
    lock = QLockFile(str(Path(temp) / "SandIsland-session.lock"))
    if folder is None and not lock.tryLock(100):
        QMessageBox.information(None, "Sandzh Island", "Sandzh Island is already running. Press Ctrl+Alt+Space to open it.")
        return 0

    data_folder = folder or Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SandIsland"
    data_folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(data_folder / "error.log"), level=logging.ERROR)
    sys.excepthook = lambda kind, value, trace: logging.error("Error", exc_info=(kind, value, trace))

    island = Island(Store(folder / "check-settings.json") if folder else None)
    island.show()
    if folder:
        import self_check
        self_check.start(island, folder)
    result = app.exec()
    lock.unlock()
    return result


if __name__ == "__main__":
    sys.exit(main())
