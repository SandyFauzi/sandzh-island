"""Sand Island: independently authored desktop capsule for this Windows laptop."""
import ctypes
from ctypes import wintypes
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import time
from functools import lru_cache

import psutil
from PyQt6.QtCore import (Qt, QTimer, QRect, QSize, QPropertyAnimation, QEasingCurve, pyqtProperty,
                          QProcess, QAbstractNativeEventFilter, QLockFile, QStandardPaths)
from PyQt6.QtGui import (QColor, QPainter, QPen, QIcon, QPixmap, QPainterPath,
                         QFont, QFontInfo, QFontDatabase, QAction, QCursor)
from PyQt6.QtWidgets import (QApplication, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QTabWidget, QProgressBar, QSlider, QListWidget,
    QListWidgetItem, QLineEdit, QComboBox, QMenu, QSystemTrayIcon, QFileDialog,
    QMessageBox, QAbstractItemView, QTabBar, QGraphicsOpacityEffect, QLayout, QSizePolicy,
    QColorDialog)

from core import Store, FocusTimer, find_localsend, handoff
from sensors import SensorWorker
from island_widgets import ActivityDial, BatteryGlyph, SingleLine, album_cover, symbol, symbol_tile
import native

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ACCENTS = ("#55e78f", "#ff789a", "#ffad43", "#6ab8ff", "#c6a2ff")
ACTIVITIES = (("activity", "Sandzh Island"), ("wave", "Now Playing"), ("timer", "Focus"),
              ("share", "File Transfer"), ("tasks", "Reminders"))
PAGE_HEIGHTS = (460, 340, 336, 390, 360)
STYLE = """
QWidget { color: #f5f5f5; font-family: 'BODY_FONT'; font-size: 14px; font-style: normal; }
QFrame#shell { background: #050506; border: 0; border-radius: 38px; }
QLabel { background: transparent; border: none; }
QLabel#muted { color: #b3b3bb; font-size: 13px; }
QLabel#heading { font-family: 'DISPLAY_FONT'; font-size: 23px; font-weight: 600; }
QLabel#timer { font-family: 'DISPLAY_FONT'; font-size: 39px; font-weight: 400; color: #ffad43; }
QLabel#metric { font-family: 'DISPLAY_FONT'; font-size: 24px; font-weight: 400; }
QLabel#caption { font-size: 12px; color: #c5c5cb; }
QLabel#activityTitle { font-size: 15px; font-weight: 500; }
QLabel#compactValue { font-size: 14px; color: #eaeaec; }
QFrame#inset { background: rgba(112,112,124,36); border-radius: 18px; }
QLabel#reading { font-family: 'DISPLAY_FONT'; font-size: 30px; font-weight: 400; }
QLabel#time { font-family: 'DISPLAY_FONT'; font-size: 42px; font-weight: 400; }
QPushButton { background: rgba(255,255,255,18); border: 1px solid transparent; border-radius: 18px; padding: 7px 12px; min-height: 20px; }
QPushButton:hover { background: #34373e; }
QPushButton:pressed { background: #40444b; }
QPushButton:focus { border: 1px solid #9be5bf; }
QPushButton:disabled { color: #70747c; background: #1c1e22; }
QPushButton#primary { background: #55e6a5; color: #0c1411; font-weight: 600; }
QPushButton#primary:hover { background: #a1f1cd; }
QPushButton#transport { background: transparent; border: none; border-radius: 28px; padding: 0; min-height: 56px; max-height: 56px; }
QPushButton#transport:hover { background: rgba(255,255,255,26); }
QPushButton#play { background: #f5f5f7; border: 0; border-radius: 28px; padding: 0; min-height: 56px; max-height: 56px; }
QPushButton#play:hover { background: #dedee4; }
QPushButton#play:focus { background: #ffc7d5; }
QPushButton#transport:focus { background: #37373c; }
QPushButton#icon { padding: 0; border-radius: 14px; background: rgba(128,128,138,46); min-height: 0; }
QPushButton#icon:hover { background: #2c2f34; }
QTabWidget::pane { border: 0; background: transparent; }
QTabWidget::tab-bar { alignment: center; }
QTabBar::tab { color: #aab2be; background: transparent; min-width: 64px; padding: 12px 6px; }
QTabBar::tab:selected { color: #0c1016; border-bottom: 2px solid transparent; }
QTabBar::tab:hover { color: #f5f5f5; }
QProgressBar { border: 0; background: transparent; }
QProgressBar::chunk { background: #9be5bf; border-radius: 2px; }
QProgressBar#timeline { background: #303034; border-radius: 2px; }
QProgressBar#timeline::chunk { background: #f3f3f6; border-radius: 2px; }
QSlider::groove:horizontal { height: 6px; background: #303034; border-radius: 3px; }
QSlider::sub-page:horizontal { background: #ececf0; border-radius: 3px; }
QSlider::handle:horizontal { background: #f5f5f5; width: 12px; margin: -4px 0; border-radius: 6px; }
QLineEdit, QComboBox { background: rgba(255,255,255,14); border: 1px solid #343a44; border-radius: 12px; padding: 8px; }
QLineEdit:focus, QComboBox:focus { border: 1px solid #9be5bf; }
QLineEdit { selection-background-color: #9be5bf; selection-color: #101113; }
QComboBox QAbstractItemView { background: #202226; selection-background-color: #3a4b42; }
QListWidget { background: transparent; border: none; outline: none; }
QListWidget::item { padding: 6px; border-radius: 9px; }
QListWidget::indicator { width: 16px; height: 16px; border: 1px solid #888891; border-radius: 8px; }
QListWidget::indicator:checked { background: #c6a2ff; border: 3px solid #352847; }
QListWidget::item:selected { background: #30383a; }
QScrollBar:vertical { background: #191b1f; width: 7px; }
QScrollBar::handle:vertical { background: #555962; border-radius: 3px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QMenu { background: #202226; border: 1px solid #44474e; padding: 6px; }
QMenu::item { padding: 7px 22px; }
QMenu::item:selected { background: #363c40; }
QToolTip { font-family: 'BODY_FONT'; font-size: 11px; font-weight: 400; color: #f5f5f5; background: #202226; border: 1px solid #41454e; border-radius: 6px; padding: 5px 8px; }
"""


@lru_cache(maxsize=1)
def interface_fonts():
    families = set(QFontDatabase.families())
    # Per-user fonts can exist on disk without appearing in Qt's Windows catalog.
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        folder = Path(local)
    folder = folder / "Microsoft/Windows/Fonts"
    if "SF Pro Text" not in families or "SF Pro Display" not in families:
        for file in folder.glob("SF*"):
            name = file.stem.lower().replace(" ", "").replace("-", "")
            if name.startswith(("sfprotext", "sfprodisplay")) and "italic" not in name and file.suffix.lower() in (".ttf", ".otf"):
                families.update(QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(file))))
    def first(installed):
        return next((font for font in installed if font in families), "Segoe UI")
    body = first(("SF Pro Text", "SF Pro Display", "Inter"))
    display = first(("SF Pro Display", "SF Pro Text", "Inter"))
    return body, display


@lru_cache(maxsize=20)
def icon(name, color="#f5f5f5"):
    pix = QPixmap(32, 32)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    if name in ("play", "next", "prev"):
        if name == "prev":
            p.translate(32, 0); p.scale(-1, 1)
        for start in ((10,) if name == "play" else (4, 15)):
            path = QPainterPath()
            path.moveTo(start, 8)
            path.quadTo(start, 7, start + 1, 7.5)
            path.lineTo(start + 13, 15)
            path.quadTo(start + 14.5, 16, start + 13, 17)
            path.lineTo(start + 1, 24.5)
            path.quadTo(start, 25, start, 24)
            path.closeSubpath()
            p.fillPath(path, QColor(color))
    elif name == "pause":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        for x in (8, 18):
            p.drawRoundedRect(x, 7, 6, 18, 1.5, 1.5)
    elif name == "more":
        for x in (9, 16, 23):
            p.drawEllipse(x - 1, 15, 2, 2)
    elif name == "pin":
        p.drawRoundedRect(10, 6, 12, 12, 3, 3); p.drawLine(16, 18, 16, 26)
    elif name == "close":
        p.drawLine(10, 10, 22, 22); p.drawLine(22, 10, 10, 22)
    elif name == "send":
        p.drawRoundedRect(5, 8, 22, 17, 4, 4)
        p.drawLine(16, 22, 16, 12); p.drawLine(16, 12, 12, 16); p.drawLine(16, 12, 20, 16)
    elif name == "music":
        p.drawLine(14, 7, 14, 23); p.drawLine(14, 7, 25, 5)
        p.drawLine(25, 5, 25, 20); p.drawLine(14, 12, 25, 10)
        p.setBrush(QColor(color)); p.drawEllipse(7, 21, 7, 5); p.drawEllipse(18, 18, 7, 5)
    elif name == "reset":
        p.drawArc(7, 7, 18, 18, 40 * 16, 290 * 16)
        p.drawLine(23, 5, 23, 12); p.drawLine(23, 12, 17, 12)
    else:
        p.setBrush(QColor("#101113")); p.drawRoundedRect(2, 8, 28, 16, 8, 8)
        p.setBrush(QColor("#9be5bf")); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(8, 13, 6, 6)
        p.setPen(QPen(QColor("#f5f5f5"), 2)); p.drawLine(18, 16, 24, 16)
    p.end()
    return QIcon(pix)


def label(text="", kind="", wrap=False):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if kind:
        w.setObjectName(kind)
    w.setWordWrap(wrap)
    return w


def button(text, callback, primary=False):
    w = QPushButton(text)
    w.setAccessibleName(text)
    if primary:
        w.setObjectName("primary")
    w.clicked.connect(callback)
    return w


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self, island):
        super().__init__()
        self.island = island

    def nativeEventFilter(self, event_type, message):
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x312:
                if msg.wParam == 0x5341:
                    self.island.manual_toggle()
                elif msg.wParam == 0x5342:
                    self.island.user_hidden = False
                    self.island.show()
                    self.island.pinned = True
                    self.island.expand(True)
                    self.island.activateWindow()
                return True, 0
        return False, 0


class MotionTabs(QTabBar):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._indicator = QRect()
        self.accent = ACCENTS[0]
        self.motion = QPropertyAnimation(self, b"indicator", self)
        self.motion.setDuration(180 if native.animations_enabled() else 0)
        self.motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.currentChanged.connect(self.move_indicator)

    @pyqtProperty(QRect)
    def indicator(self):
        return self._indicator

    @indicator.setter
    def indicator(self, rect):
        self._indicator = rect
        self.update()

    def selected_rect(self):
        rect = self.tabRect(max(0, self.currentIndex()))
        return rect.adjusted(4, 6, -4, -6)

    def move_indicator(self, *_):
        self.motion.stop()
        self.motion.setStartValue(self._indicator if self._indicator.isValid() else self.selected_rect())
        self.motion.setEndValue(self.selected_rect())
        self.motion.start()

    def resizeEvent(self, event):
        self.indicator = self.selected_rect()
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.accent))
        radius = self._indicator.height() / 2
        p.drawRoundedRect(self._indicator, radius, radius)
        p.setFont(self.font())
        hover = self.tabAt(self.mapFromGlobal(QCursor.pos())) if self.underMouse() else -1
        for index in range(self.count()):
            p.setPen(QColor("#f5f5f5" if index == hover else "#aab2be"))
            p.drawText(self.tabRect(index), Qt.AlignmentFlag.AlignCenter, self.tabText(index))
        # Dark text follows the moving fill, keeping contrast throughout the transition.
        pill = QPainterPath()
        pill.addRoundedRect(float(self._indicator.x()), float(self._indicator.y()),
                            float(self._indicator.width()), float(self._indicator.height()), radius, radius)
        p.save()
        p.setClipPath(pill)
        p.setPen(QColor("#0c1016"))
        for index in range(self.count()):
            p.drawText(self.tabRect(index), Qt.AlignmentFlag.AlignCenter, self.tabText(index))
        p.restore()
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#0c1016"), 1))
            p.drawRoundedRect(self._indicator.adjusted(2, 2, -2, -2), radius - 2, radius - 2)


class Island(QWidget):
    def __init__(self, store=None, smoke=False):
        super().__init__()
        self.smoke = smoke
        self.store = store or Store()
        self.focus = FocusTimer()
        self.pinned = self.store.data["pinned"]
        self.expanded = False
        self.user_hidden = False
        self.fullscreen_hidden = False
        self.menu_open = False
        self.files = []
        self.media = {"title": "", "artist": "", "playing": False, "available": False}
        self.audio = native.Volume()
        self.localsend = find_localsend(self.store.data["localsend"])
        self.downloads = native.downloads_folder()
        self.net_previous = (time.monotonic(), psutil.net_io_counters())
        self.toast_until = 0
        self.last_power = None
        self.last_volume = None
        self.header_symbol = None
        self.toast_text = ""
        self.last_stats = 0
        self.cpu_temperature = None
        self.gpu_data = {}
        self.glass_applied = False
        self.setWindowTitle("Sandzh Island")
        self.setWindowIcon(icon("island"))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAcceptDrops(True)
        self.setMinimumSize(80, 8)
        self.resize(286, 48)
        body, display = interface_fonts()
        QApplication.instance().setFont(QFont(body, 10))
        self.theme = STYLE.replace("BODY_FONT", body).replace("DISPLAY_FONT", display)
        self.setStyleSheet(self.theme)
        # The top-level surface owns its geometry. A top-level Qt layout would
        # propagate wrapped tab-page height hints into HWND minimum tracking.
        self.shell = QFrame(self)
        self.shell.setObjectName("shell")
        self.shell.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.layout = QVBoxLayout(self.shell)
        self.layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.layout.setContentsMargins(22, 0, 22, 6)
        self.layout.setSpacing(0)
        self.header = QWidget()
        self.header.setFixedHeight(42)
        row = QHBoxLayout(self.header)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        self.dot = label()
        self.dot.setFixedSize(26, 26)
        self.dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.summary = SingleLine("Sandzh Island", "activityTitle")
        self.summary.setToolTip("Hover to open · click to pin")
        self.clock_label = label("", "compactValue")
        row.addWidget(self.dot)
        row.addWidget(self.summary, 1)
        row.addWidget(self.clock_label)
        self.more = QPushButton()
        self.more.setObjectName("icon")
        self.more.setFixedSize(28, 28)
        self.more.setIcon(icon("more"))
        self.more.setAccessibleName("Sandzh Island settings")
        self.more.setToolTip("Settings")
        self.more.clicked.connect(self.open_menu)
        row.addWidget(self.more)
        self.layout.addWidget(self.header)
        self.tabs = QTabWidget()
        self.tabs.setTabBar(MotionTabs(self.tabs))
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.setTabPosition(QTabWidget.TabPosition.South)
        self.tabs.setAccessibleName("Activity panel")
        self.tabs.setMinimumSize(0, 0)
        self.tabs.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.layout.addWidget(self.tabs, 1)
        self.build_overview()
        self.build_media()
        self.build_focus()
        self.build_transfer()
        self.build_tasks()
        self.tab_fade = QPropertyAnimation(self)
        self.tab_fade.setPropertyName(b"opacity")
        self.tab_fade.setDuration(150 if native.animations_enabled() else 0)
        self.tab_fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.tab_fade.finished.connect(self.finish_tab_fade)
        self.page_effects = []
        for index in range(self.tabs.count()):
            effect = QGraphicsOpacityEffect(self.tabs.widget(index))
            self.tabs.widget(index).setGraphicsEffect(effect)
            effect.setOpacity(1)
            effect.setEnabled(False)
            self.page_effects.append(effect)
        self.tabs.hide()
        self.animation = QPropertyAnimation(self, b"geometry", self)
        self.animation.setEasingCurve(QEasingCurve.Type.OutQuint)
        self.animation.setDuration(300 if native.animations_enabled() else 0)
        self.animation.finished.connect(self.animation_finished)
        self.hover_timer = QTimer(self)
        self.hover_timer.setSingleShot(True)
        self.hover_timer.setInterval(140)
        self.hover_timer.timeout.connect(lambda: self.expand(True))
        self.leave_timer = QTimer(self)
        self.leave_timer.setSingleShot(True)
        self.leave_timer.setInterval(650)
        self.leave_timer.timeout.connect(self.try_collapse)
        self.tray = QSystemTrayIcon(icon("island"), self)
        self.tray.setToolTip("Sandzh Island · Ctrl+Alt+Space")
        self.tray_menu = QMenu(self)
        self.tray_menu.addAction("Open Sandzh Island", self.reveal)
        self.tray_menu.addAction("Settings", self.open_menu)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction("Quit", self.quit)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(lambda reason: self.reveal() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        if not smoke:
            self.tray.show()
        self.media_process = QProcess(self)
        self.media_process.readyReadStandardOutput.connect(self.read_media)
        self.media_buffer = b""
        self.media_process.finished.connect(self.media_stopped)
        self.sensor_worker = SensorWorker(self)
        self.sensor_worker.sample.connect(self.sensor_sample)
        if not smoke:
            self.sensor_worker.start()
        self.tabs.currentChanged.connect(self.tab_changed)
        self.sensor_timer = QTimer(self)
        self.sensor_timer.setInterval(10000)
        self.sensor_timer.timeout.connect(self.request_cpu_temperature)
        if not smoke:
            self.start_media()
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(1000)
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh_timer.start()
        self.download_timer = QTimer(self)
        self.download_timer.setInterval(15000)
        self.download_timer.timeout.connect(self.scan_downloads)
        self.download_timer.start()
        self.screens = QApplication.instance().screens()
        app = QApplication.instance()
        app.screenAdded.connect(self.screens_changed)
        app.screenRemoved.connect(self.screens_changed)
        for screen in self.screens:
            screen.availableGeometryChanged.connect(self.reposition)
        self.screen_name = self.store.data["screen"]
        self.reposition()
        self.apply_material()
        self.hotkeys = Hotkeys(self)
        app.installNativeEventFilter(self.hotkeys)
        self.registered_hotkeys = []
        if not smoke:
            for identifier, key in ((0x5341, 0x44), (0x5342, 0x20)):
                if native.user32.RegisterHotKey(None, identifier, 0x4003, key):
                    self.registered_hotkeys.append(identifier)
            if len(self.registered_hotkeys) != 2:
                self.notify("Some shortcuts are in use by another app. Use the tray icon.")
        QApplication.clipboard().dataChanged.connect(self.clipboard_changed)
        psutil.cpu_percent(None)
        self.refresh()
        self.scan_downloads()
        if self.pinned:
            self.expand(True)

    def page(self, title):
        page = QWidget()
        page.setMinimumSize(0, 0)
        page.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
        layout = QVBoxLayout(page)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        layout.setContentsMargins(4, 16, 4, 2)
        layout.setSpacing(8)
        self.tabs.addTab(page, title)
        return layout

    def build_overview(self):
        layout = self.page("Overview")
        layout.setSpacing(6)
        layout.setContentsMargins(0, 6, 0, 2)
        top = QHBoxLayout()
        time_group = QVBoxLayout()
        time_group.setSpacing(0)
        self.desktop_clock = label("", "time")
        self.date_label = label("", "muted")
        time_group.addWidget(self.desktop_clock)
        time_group.addWidget(self.date_label)
        power = QGridLayout()
        power.setHorizontalSpacing(6)
        power.setVerticalSpacing(0)
        self.battery_glyph = BatteryGlyph()
        self.battery_label = label()
        self.battery_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.power_source = label("", "muted")
        self.power_source.setAlignment(Qt.AlignmentFlag.AlignRight)
        power.addWidget(self.battery_glyph, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        power.addWidget(self.battery_label, 0, 1)
        power.addWidget(self.power_source, 1, 0, 1, 2)
        top.addLayout(time_group, 1)
        top.addLayout(power)
        layout.addLayout(top)
        self.metrics = {}
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(8)
        for name, accent in zip(("CPU", "GPU", "RAM"), (ACCENTS[0], ACCENTS[3], ACCENTS[4])):
            value = label("—", "metric")
            bar = ActivityDial(label(name, "caption"), value, accent, 98)
            metrics_row.addWidget(bar, 1)
            self.metrics[name] = value, bar
        layout.addLayout(metrics_row)
        hardware_card = QFrame()
        hardware_card.setObjectName("inset")
        hardware = QGridLayout(hardware_card)
        hardware.setContentsMargins(15, 6, 14, 7)
        hardware.setHorizontalSpacing(14)
        hardware.setVerticalSpacing(0)
        self.gpu_temperature_value = label("—", "reading")
        self.gpu_temperature_value.setStyleSheet("QLabel#reading { font-size: 23px; color: #ffad43; }")
        self.cpu_temperature_value = label("—", "reading")
        self.cpu_temperature_value.setStyleSheet("QLabel#reading { font-size: 23px; }")
        self.gpu_clock_value = label("—", "reading")
        self.gpu_clock_value.setStyleSheet("QLabel#reading { font-size: 16px; }")
        self.cpu_clock_value = label("—", "reading")
        self.cpu_clock_value.setStyleSheet("QLabel#reading { font-size: 16px; }")
        for column, (name, reading, clock) in enumerate((("CPU", self.cpu_temperature_value, self.cpu_clock_value), ("GPU", self.gpu_temperature_value, self.gpu_clock_value))):
            pair = QHBoxLayout()
            pair.setSpacing(8)
            pair.addWidget(reading)
            pair.addWidget(label(f"{name} temp", "muted"))
            pair.addStretch()
            hardware.addLayout(pair, 0, column)
            hardware.addWidget(clock, 1, column)
        layout.addWidget(hardware_card)
        self.clock_stats = label("CPU clock — · GPU —", "muted")
        self.thermal_stats = label("CPU temp — · GPU —", "muted")
        self.clock_stats.hide()
        self.thermal_stats.hide()
        self.thermal_stats.setToolTip("CPU temperature unavailable.\nRun LibreHardwareMonitor or OpenHardwareMonitor.")
        self.cpu_temperature_value.setToolTip(self.thermal_stats.toolTip())
        self.gpu_name = SingleLine("GPU sensors run while this panel is open.", "muted")
        self.gpu_name.setToolTip("NVIDIA NVML: readings directly from the driver. Paused while this panel is closed.")
        layout.addWidget(self.gpu_name)
        self.network_label = SingleLine("", "muted")
        self.download_label = label("Checking downloads…", "muted")
        layout.addWidget(self.network_label)
        self.download_label.hide()
        row = QHBoxLayout()
        row.setSpacing(8)
        projects = Path("S:/Code") if Path("S:/Code").is_dir() else Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        row.addWidget(button("S:\\Code" if projects == Path("S:/Code") else "Documents", lambda: self.open_path(projects)))
        self.download_button = button("Downloads", lambda: self.open_path(self.downloads))
        row.addWidget(self.download_button)
        row.addWidget(button("System", lambda: os.startfile("ms-settings:")))
        layout.addLayout(row)

    def build_media(self):
        layout = self.page("Media")
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(12)
        meta = QHBoxLayout()
        self.music_tile = symbol_tile("music", ACCENTS[1], 64, artwork=True)
        self.music_placeholder = self.music_tile.pixmap()
        self.cover = None
        meta.setSpacing(14)
        title_group = QVBoxLayout()
        title_group.setSpacing(4)
        self.media_title = SingleLine("No media playing", "heading")
        self.artist = SingleLine("", "muted")
        title_group.addStretch()
        title_group.addWidget(self.media_title)
        title_group.addWidget(self.artist)
        title_group.addStretch()
        meta.addWidget(self.music_tile)
        meta.addLayout(title_group, 1)
        layout.addLayout(meta)
        self.timeline_row = QWidget()
        times = QHBoxLayout(self.timeline_row)
        times.setContentsMargins(0, 0, 0, 0)
        self.elapsed_label = label("", "caption")
        self.remaining_label = label("", "caption")
        self.timeline = QProgressBar()
        self.timeline.setObjectName("timeline")
        self.timeline.setAccessibleName("Playback position")
        self.timeline.setTextVisible(False)
        self.timeline.setRange(0, 1000)
        self.timeline.setFixedHeight(5)
        times.addWidget(self.elapsed_label)
        times.addWidget(self.timeline, 1)
        times.addWidget(self.remaining_label)
        layout.addWidget(self.timeline_row)
        row = QHBoxLayout()
        row.setSpacing(22)
        row.addStretch()
        self.media_buttons = []
        for name, key, hint in (("prev", 0xB1, "Previous track"), ("play", 0xB3, "Play or pause"), ("next", 0xB0, "Next track")):
            w = QPushButton()
            w.setIcon(icon(name, "#141015" if name == "play" else "#f5f7fa"))
            w.setIconSize(QSize(32, 32))
            w.setObjectName("play" if name == "play" else "transport")
            w.setFixedSize(56, 56); w.setToolTip(hint); w.setAccessibleName(hint)
            w.clicked.connect(lambda checked=False, k=key: native.media_key(k))
            row.addWidget(w); self.media_buttons.append(w)
        row.addStretch()
        layout.addLayout(row)
        self.volume_label = label("System volume", "muted")
        layout.addWidget(self.volume_label)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setAccessibleName("System volume")
        self.volume.valueChanged.connect(self.audio.set)
        layout.addWidget(self.volume)
        self.volume.setToolTip("Controls the active Windows audio device.")

    def build_focus(self):
        layout = self.page("Focus")
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(10)
        title = QHBoxLayout()
        self.focus_state = label("Ready", "caption")
        title.addWidget(label("Session length", "muted"))
        title.addStretch()
        self.duration = QComboBox()
        for minutes in (5, 15, 25, 45, 60):
            self.duration.addItem(f"{minutes} min", minutes)
        self.duration.setCurrentIndex(2)
        self.duration.setAccessibleName("Focus duration")
        self.duration.currentIndexChanged.connect(lambda: self.focus.reset(self.duration.currentData()))
        title.addWidget(self.duration)
        layout.addLayout(title)
        self.timer_label = label("25:00", "timer")
        self.focus_progress = ActivityDial(self.focus_state, self.timer_label, ACCENTS[2], 148)
        self.focus_progress.setAccessibleName("Focus time remaining")
        layout.addWidget(self.focus_progress)
        row = QHBoxLayout()
        row.addStretch()
        self.focus_button = button("Start focus", self.toggle_focus, True)
        self.focus_button.setMinimumWidth(148)
        row.addWidget(self.focus_button)
        reset = QPushButton()
        reset.setIcon(icon("reset"))
        reset.setFixedSize(52, 38)
        reset.setAccessibleName("Reset timer")
        reset.setToolTip("Reset timer")
        reset.clicked.connect(self.reset_focus)
        row.addWidget(reset)
        row.addStretch()
        layout.addLayout(row)

    def build_transfer(self):
        layout = self.page("Send")
        layout.setContentsMargins(0, 10, 0, 0)
        head = QHBoxLayout()
        mark = symbol_tile("share", ACCENTS[3], 48)
        head.addWidget(mark)
        names = QVBoxLayout()
        names.setSpacing(2)
        names.addWidget(label("LocalSend", "heading"))
        self.localsend_label = label("Ready to send" if self.localsend else "Choose LocalSend in settings.", "muted")
        names.addWidget(self.localsend_label)
        head.addLayout(names, 1)
        self.file_count = label("0", "reading")
        self.file_count.setStyleSheet("QLabel#reading { font-size: 32px; color: #80c7ff; }")
        head.addWidget(self.file_count)
        layout.addLayout(head)
        self.drop_target = button("Drop files here", self.choose_files)
        self.drop_target.setIcon(symbol("share", ACCENTS[3]))
        self.drop_target.setIconSize(QSize(40, 40))
        self.drop_target.setStyleSheet("QPushButton { background: rgba(60,130,235,24); color: #a7d3ff; border: 1px dashed #34485e; border-radius: 18px; } QPushButton:hover, QPushButton:focus { border-color: #6ab8ff; }")
        self.drop_target.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.drop_target, 1)
        self.file_list = QListWidget()
        self.file_list.setAccessibleName("Files to open in LocalSend")
        self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        layout.addWidget(self.file_list, 1)
        self.transfer_status = label("No files selected.", "muted", True)
        layout.addWidget(self.transfer_status)
        row = QHBoxLayout()
        row.addWidget(button("Choose files", self.choose_files))
        row.addWidget(button("Folder", self.choose_folder))
        row.addWidget(button("Clear", self.clear_files))
        layout.addLayout(row)
        self.send_button = button("Continue in LocalSend", self.send_files, True)
        layout.addWidget(self.send_button)
        self.update_files()

    def build_tasks(self):
        layout = self.page("Tasks")
        layout.setContentsMargins(0, 10, 0, 0)
        head = QHBoxLayout()
        head.addWidget(symbol_tile("tasks", ACCENTS[4], 43))
        head.addWidget(label("Today", "heading"))
        self.task_count = label("", "muted")
        self.task_count.setStyleSheet("color: #c3abff; font-size: 13px;")
        head.addStretch()
        head.addWidget(self.task_count)
        layout.addLayout(head)
        self.tasks_empty = label("No reminders yet", "muted")
        self.tasks_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tasks_empty.setStyleSheet("QLabel { background: rgba(166,125,231,17); border-radius: 16px; color: #c3b4d3; }")
        layout.addWidget(self.tasks_empty, 1)
        self.task_list = QListWidget()
        self.task_list.setAccessibleName("Task list; press Space to mark complete")
        self.task_list.itemChanged.connect(self.save_tasks)
        layout.addWidget(self.task_list, 1)
        for task in self.store.data["tasks"]:
            self.add_task_item(task["text"], task["done"])
        self.update_task_count()
        self.task_entry = QLineEdit()
        self.task_entry.setPlaceholderText("Add a task, then press Enter")
        self.task_entry.setAccessibleName("New task")
        self.task_entry.setMaxLength(200)
        self.task_entry.returnPressed.connect(self.add_task)
        layout.addWidget(self.task_entry)
        layout.addWidget(button("Delete selected task", self.remove_task))
        self.task_list.setToolTip("Double-click a task to edit it.")

    def save(self):
        try:
            self.store.save()
        except OSError:
            self.notify("Settings could not be saved. Check the app data folder permissions.")

    def add_task_item(self, text, done=False):
        self.task_list.blockSignals(True)
        item = QListWidgetItem(text)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
        item.setCheckState(Qt.CheckState.Checked if done else Qt.CheckState.Unchecked)
        self.task_list.addItem(item)
        self.task_list.blockSignals(False)

    def add_task(self):
        text = self.task_entry.text().strip()
        if text and self.task_list.count() < 100:
            self.add_task_item(text)
            self.task_entry.clear()
            self.save_tasks()

    def remove_task(self):
        row = self.task_list.currentRow()
        if row >= 0:
            self.task_list.takeItem(row)
            self.save_tasks()

    def save_tasks(self, *_):
        self.store.data["tasks"] = [{"text": self.task_list.item(i).text()[:200],
                                     "done": self.task_list.item(i).checkState() == Qt.CheckState.Checked}
                                    for i in range(self.task_list.count())]
        self.save()
        self.update_task_count()

    def update_task_count(self):
        total = self.task_list.count()
        done = sum(self.task_list.item(i).checkState() == Qt.CheckState.Checked for i in range(total))
        self.task_count.setText(f"{done}/{total} done" if total else "")
        self.tasks_empty.setVisible(not total)
        self.task_list.setVisible(bool(total))

    def screen_target(self):
        return next((s for s in QApplication.screens() if s.name() == self.screen_name), QApplication.primaryScreen())

    def target_rect(self, expanded=None):
        expanded = self.expanded if expanded is None else expanded
        g = self.screen_target().availableGeometry()
        edge = not expanded and self.store.data["edge_bar"]
        width = min(456 if expanded else 112 if edge else 286, g.width())
        height = min(PAGE_HEIGHTS[self.tabs.currentIndex()] if expanded else 8 if edge else 48, g.height())
        y = g.top() if edge else min(g.top() + self.store.data["offset"], g.bottom() - height + 1)
        return QRect(g.center().x() - width // 2, y, width, height)

    def reposition(self, *_):
        self.animation.stop()
        self.setGeometry(self.target_rect())
        self.animation_finished()

    def screens_changed(self, *_):
        for screen in QApplication.screens():
            if screen not in self.screens:
                screen.availableGeometryChanged.connect(self.reposition)
        self.screens = QApplication.screens()
        self.reposition()

    def expand(self, expanded):
        if expanded == self.expanded:
            return
        self.expanded = expanded
        self.shell.show()
        self.header.setVisible(expanded or not self.store.data["edge_bar"])
        if expanded:
            self.tabs.show()
        else:
            self.tabs.hide()
        self.animation.stop()
        self.animation.setDuration((300 if expanded else 220) if native.animations_enabled() else 0)
        self.animation.setEasingCurve(QEasingCurve.Type.OutQuint if expanded else QEasingCurve.Type.InOutCubic)
        self.animation.setStartValue(self.geometry())
        self.animation.setEndValue(self.target_rect())
        self.animation.start()
        self.update_sensor_activity()
        if expanded:
            self.last_stats = 0
            self.refresh()
            self.scan_downloads()

    def animation_finished(self):
        self.layout.setContentsMargins(22 if self.expanded else 16, 0, 22 if self.expanded else 16, 6 if self.expanded else 0)
        edge = not self.expanded and self.store.data["edge_bar"]
        self.shell.setVisible(not edge)
        self.header.setVisible(not edge)
        self.more.setVisible(self.expanded)
        self.update_activity_header()
        self.apply_material()
        self.layout.activate()
        self.shell.setGeometry(self.rect())
        self.tabs.updateGeometry()
        self.update()

    def paintEvent(self, event):
        if not self.expanded and self.store.data["edge_bar"] and self.height() <= 12:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            color = QColor(self.store.data["bar_color"])
            color.setAlpha(230)
            border = QColor(color)
            border.setAlpha(150)
            painter.setPen(QPen(border, 1))
            painter.setBrush(color)
            painter.drawRoundedRect(self.rect().adjusted(1, 0, -1, -1), 4, 4)
        super().paintEvent(event)

    def resizeEvent(self, event):
        if hasattr(self, "shell"):
            self.shell.setGeometry(self.rect())
        if hasattr(self, "store"):
            ratio = self.devicePixelRatioF()
            native.round_window(self.winId(), round(self.width() * ratio), round(self.height() * ratio),
                                round(min(self.height() / 2, 38 if self.expanded else 24) * ratio))
        super().resizeEvent(event)

    def apply_material(self):
        edge = not self.expanded and self.store.data["edge_bar"]
        self.glass_applied = native.glass_effect(self.winId(), self.store.data["glass"] and not edge)
        material = self.store.data["glass"]
        index = self.tabs.currentIndex()
        signature = (material, index, self.expanded)
        if getattr(self, "material_signature", None) != signature:
            tint = "rgba(4,4,6,230)" if material else "#050506"
            accent = ACCENTS[index]
            self.tabs.tabBar().accent = accent
            radius = 38 if self.expanded else 24
            self.setStyleSheet(self.theme + f"\nQFrame#shell {{ background: {tint}; border-radius: {radius}px; }}\n"
                              f"QPushButton#primary {{ background: {accent}; color: #0c1016; }}\n"
                              "QTabBar::tab:selected { color: #0c1016; }\n"
                              "QSlider::sub-page:horizontal { background: #f3f3f6; }")
            self.material_signature = signature

    def tab_changed(self, index):
        self.tab_fade.stop()
        for effect in self.page_effects:
            effect.setOpacity(1)
            effect.setEnabled(False)
        effect = self.page_effects[index]
        effect.setEnabled(True)
        self.tab_fade.setTargetObject(effect)
        self.tab_fade.setStartValue(.85)
        self.tab_fade.setEndValue(1.0)
        self.tab_fade.start()
        if self.expanded:
            self.animation.stop()
            self.animation.setDuration(240 if native.animations_enabled() else 0)
            self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.animation.setStartValue(self.geometry())
            self.animation.setEndValue(self.target_rect())
            self.animation.start()
        self.apply_material()
        self.last_stats = 0
        self.update_sensor_activity()
        self.refresh()

    def finish_tab_fade(self):
        for effect in self.page_effects:
            effect.setOpacity(1)
            effect.setEnabled(False)

    def update_sensor_activity(self):
        if not hasattr(self, "sensor_worker"):
            return
        active = self.expanded and self.tabs.currentIndex() == 0 and self.isVisible() and not self.user_hidden and not self.fullscreen_hidden
        self.sensor_worker.set_active(active)
        if active:
            self.sensor_timer.start()
            self.request_cpu_temperature()
        else:
            self.sensor_timer.stop()

    def request_cpu_temperature(self):
        if self.media_process.state() == QProcess.ProcessState.Running:
            self.media_process.write(b"sensors\n")

    def sensor_sample(self, data):
        self.gpu_data = data
        self.render_hardware()

    def render_hardware(self):
        gpu = self.gpu_data
        value, bar = self.metrics["GPU"]
        value.setText(f"{gpu['load']}%" if gpu.get("load") is not None else "—")
        bar.setValue(gpu.get("load"))
        name = gpu.get("name", "GPU sensor unavailable")
        used, total = gpu.get("memory_used"), gpu.get("memory_total")
        suffix = f" · VRAM {used / 2**30:.1f}/{total / 2**30:.0f} GB" if used is not None and total else ""
        self.gpu_name.setText(name.replace("NVIDIA GeForce ", "") + suffix)
        freq = getattr(self, "cpu_frequency", None)
        cpu_clock = f"{freq / 1000:.2f} GHz" if freq else "—"
        gpu_clock = f"{gpu['clock']} MHz" if gpu.get("clock") is not None else "—"
        self.clock_stats.setText(f"CPU clock {cpu_clock}  ·  GPU {gpu_clock}")
        self.cpu_clock_value.setText(cpu_clock)
        self.gpu_clock_value.setText(gpu_clock)
        self.clock_stats.setToolTip("CPU clock: reported by Windows, not effective per-core clock.\nGPU clock: NVIDIA NVML.")
        cpu_temp = f"{self.cpu_temperature:.0f}°C" if self.cpu_temperature is not None else "unavailable"
        gpu_temp = f"{gpu['temperature']}°C" if gpu.get("temperature") is not None else "—"
        self.thermal_stats.setText(f"CPU temp {cpu_temp}  ·  GPU {gpu_temp}")
        self.cpu_temperature_value.setText(f"{self.cpu_temperature:.0f}°" if self.cpu_temperature is not None else "—")
        self.gpu_temperature_value.setText(f"{gpu['temperature']}°" if gpu.get("temperature") is not None else "—")
        self.gpu_temperature_value.setToolTip(f"GPU temperature: {gpu_temp}\nSource: NVIDIA NVML")
        self.cpu_clock_value.setToolTip(self.clock_stats.toolTip())

    def enterEvent(self, event):
        self.leave_timer.stop()
        self.hover_timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hover_timer.stop()
        self.leave_timer.start()
        super().leaveEvent(event)

    def try_collapse(self):
        editing = isinstance(QApplication.focusWidget(), QLineEdit) and self.isActiveWindow()
        if not self.pinned and not self.menu_open and not editing and QApplication.activePopupWidget() is None and not self.geometry().contains(QCursor.pos()):
            self.expand(False)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.open_menu()
        elif event.button() == Qt.MouseButton.LeftButton and event.position().y() < 48:
            self.pinned = not self.pinned
            self.store.data["pinned"] = self.pinned
            self.save()
            self.expand(self.pinned)
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.pinned = False
            self.store.data["pinned"] = False
            self.save()
            self.expand(False)
            self.clearFocus()
        else:
            super().keyPressEvent(event)

    def reveal(self):
        self.user_hidden = False
        self.show()
        self.expand(True)
        self.activateWindow()
        self.update_sensor_activity()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.update_sensor_activity)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.update_sensor_activity()

    def manual_toggle(self):
        self.user_hidden = not self.user_hidden
        self.setVisible(not self.user_hidden and not self.fullscreen_hidden)
        self.update_sensor_activity()

    def notify(self, text):
        self.toast_until = time.monotonic() + 5
        self.toast_text = " ".join(text.split())
        self.update_activity_header()

    def update_activity_header(self):
        index = self.tabs.currentIndex() if self.expanded else 0
        detail = "" if self.expanded else self.desktop_clock.text()
        compact_music = False
        title = ACTIVITIES[index][1]
        if time.monotonic() < self.toast_until:
            title = self.toast_text
        elif not self.expanded:
            if self.focus.deadline is not None:
                index, title, detail = 2, "Focus", self.timer_label.text()
            elif self.media.get("playing"):
                index, title, detail = 1, self.media.get("title") or "Now Playing", ""
                compact_music = True
        glyph = ACTIVITIES[index][0]
        ratio = self.devicePixelRatioF()
        key = (glyph, ratio, compact_music, self.cover.cacheKey() if compact_music and self.cover else 0)
        if self.header_symbol != key:
            if compact_music:
                art = self.cover or self.music_placeholder
                pixels = round(24 * ratio)
                small = art.scaled(pixels, pixels, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                small.setDevicePixelRatio(ratio)
                self.dot.setPixmap(small)
            else:
                self.dot.setPixmap(symbol(glyph, ACCENTS[index]).pixmap(QSize(23, 23), ratio))
            self.header_symbol = key
        self.summary.setText(title)
        if compact_music:
            if self.clock_label.pixmap().isNull():
                self.clock_label.setPixmap(symbol("wave", ACCENTS[1]).pixmap(QSize(20, 20), ratio))
        else:
            self.clock_label.setText(detail)
        self.clock_label.setVisible(bool(detail) or compact_music)

    def refresh(self):
        now = datetime.now()
        self.desktop_clock.setText(now.strftime("%H:%M"))
        day = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][now.weekday()]
        month = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][now.month - 1]
        self.date_label.setText(f"{day}, {now.day:02d} {month}")
        stamp = time.monotonic()
        if self.expanded and self.isVisible() and not self.user_hidden and not self.fullscreen_hidden and self.tabs.currentIndex() == 0 and stamp - self.last_stats >= 2:
            self.last_stats = stamp
            cpu = psutil.cpu_percent(None)
            memory = psutil.virtual_memory()
            self.metrics["CPU"][0].setText(f"{cpu:.0f}%")
            self.metrics["CPU"][1].setValue(round(cpu))
            self.metrics["RAM"][0].setText(f"{memory.percent:.0f}%")
            self.metrics["RAM"][0].setToolTip(f"{memory.used / 2**30:.1f} / {memory.total / 2**30:.1f} GB RAM")
            self.metrics["RAM"][1].setValue(round(memory.percent))
            frequency = psutil.cpu_freq()
            self.cpu_frequency = frequency.current if frequency else None
            self.render_hardware()
            previous_time, previous_io = self.net_previous
            io = psutil.net_io_counters()
            elapsed = max(.1, stamp - previous_time)
            down = max(0, io.bytes_recv - previous_io.bytes_recv) / elapsed / 1024
            up = max(0, io.bytes_sent - previous_io.bytes_sent) / elapsed / 1024
            self.network_label.setText(f"Network    ↓ {down:.0f} KB/s     ↑ {up:.0f} KB/s")
            self.net_previous = stamp, io
        battery = psutil.sensors_battery()
        power_text = "Unavailable"
        power_source = "Battery"
        if battery:
            power_text = f"{battery.percent:.0f}%"
            power_source = "Plugged in" if battery.power_plugged else "On battery"
            if self.last_power is not None and self.last_power != battery.power_plugged:
                self.notify(f"{power_source} · {power_text}")
            self.last_power = battery.power_plugged
        self.power_source.setText(power_source)
        self.battery_glyph.setVisible(battery is not None)
        self.battery_glyph.set_charge(battery.percent if battery else None, battery.power_plugged if battery else False)
        self.battery_label.setText(power_text)
        if self.focus.completed():
            self.notify("Focus session complete. Time for a break.")
            self.tray.showMessage("Focus complete", "Time for a break.") if not self.smoke else None
            QApplication.beep()
        seconds = self.focus.seconds()
        timer_text = f"{seconds // 60:02d}:{seconds % 60:02d}"
        self.timer_label.setText(timer_text)
        self.focus_progress.setValue(round(seconds / self.focus.duration * 100))
        self.focus_state.setText("Focusing" if self.focus.deadline is not None else "Complete" if seconds == 0 else "Paused" if seconds < self.focus.duration else "Ready")
        self.focus_button.setText("Pause" if self.focus.deadline is not None else "Start focus" if seconds == self.focus.duration else "Resume")
        self.focus_button.setIcon(icon("pause" if self.focus.deadline is not None else "play", "#15100a"))
        self.duration.setEnabled(self.focus.deadline is None and seconds == self.focus.duration)
        self.media_title.setText(self.media.get("title") or "No media playing")
        if self.expanded and self.tabs.currentIndex() == 1:
            timeline = self.media.get("timeline")
            self.timeline_row.setVisible(bool(timeline and timeline["duration"] > 0))
            if timeline and timeline["duration"] > 0:
                duration = timeline["duration"]
                position = timeline["position"]
                if self.media.get("playing") and timeline["updated"] > 0:
                    position += max(0, time.time() - timeline["updated"]) * timeline["rate"]
                position = max(0, min(duration, position))
                self.timeline.setValue(round(1000 * position / duration))
                elapsed, remaining = int(position), int(duration - position)
                self.elapsed_label.setText(f"{elapsed // 60}:{elapsed % 60:02d}")
                self.remaining_label.setText(f"−{remaining // 60}:{remaining % 60:02d}")
        self.artist.setText(self.media.get("artist") or ("Windows media session" if self.media.get("title") else "Play music or video in a Windows app."))
        self.media_buttons[1].setIcon(icon("pause" if self.media.get("playing") else "play", "#141015"))
        volume = self.audio.read()
        if volume is None and int(stamp) % 5 == 0:
            self.audio.close(); self.audio = native.Volume()
        self.volume.setEnabled(volume is not None)
        if volume:
            value, muted = volume
            self.volume_label.setText(f"System volume   {value}%" + (" · Muted" if muted else ""))
            if not self.volume.isSliderDown():
                self.volume.blockSignals(True); self.volume.setValue(value); self.volume.blockSignals(False)
            if self.last_volume is not None and volume != self.last_volume and not self.volume.isSliderDown():
                self.notify(self.volume_label.text())
            self.last_volume = volume
        else:
            self.volume_label.setText("Audio device unavailable")
        self.update_activity_header()
        if not self.smoke:
            hidden = self.store.data["fullscreen_hide"] and native.fullscreen_on(native.native_monitor(self.winId()))
            if hidden != self.fullscreen_hidden:
                self.fullscreen_hidden = hidden
                self.setVisible(not hidden and not self.user_hidden)
                self.update_sensor_activity()

    def toggle_focus(self):
        self.focus.pause() if self.focus.deadline is not None else self.focus.start()
        self.refresh()

    def reset_focus(self):
        self.focus.reset(self.duration.currentData())
        self.refresh()

    def start_media(self):
        self.media_process.setProgram(str(ROOT / "MediaBridge.exe"))
        self.media_process.setArguments([])
        self.media_process.start()

    def media_stopped(self, *_):
        self.media = {"title": "", "artist": "", "playing": False, "available": False}
        self.cover = None
        self.music_tile.setPixmap(self.music_placeholder)

    def read_media(self):
        self.media_buffer += bytes(self.media_process.readAllStandardOutput())
        while b"\n" in self.media_buffer:
            line, self.media_buffer = self.media_buffer.split(b"\n", 1)
            try:
                value = json.loads(line.decode("utf-8-sig"))
                if isinstance(value, dict):
                    if value.get("type") == "cpu_temperature":
                        self.cpu_temperature = value.get("value")
                        self.render_hardware()
                    elif value.get("type") == "playback":
                        self.media.update(playing=value["playing"], timeline=value["timeline"])
                    else:
                        self.cover = album_cover(value.pop("artwork", None), 64, self.devicePixelRatioF())
                        self.music_tile.setPixmap(self.cover or self.music_placeholder)
                        self.media = value
            except (ValueError, UnicodeError):
                pass

    def clipboard_changed(self):
        if not self.store.data["clipboard"]:
            return
        data = QApplication.clipboard().mimeData()
        if data and data.hasText():
            self.notify("Copied: " + " ".join(data.text().split())[:180])
        elif data and data.hasImage():
            self.notify("Image copied to clipboard")
        elif data and data.hasUrls():
            self.notify(f"{len(data.urls())} files copied")

    def scan_downloads(self):
        if not self.expanded or self.tabs.currentIndex() != 0 or self.user_hidden or self.fullscreen_hidden:
            return
        try:
            active = [p for p in self.downloads.iterdir() if p.suffix.lower() in (".crdownload", ".part", ".download")]
            self.download_label.setText(f"{len(active)} browser downloads in progress" if active else "No active browser downloads")
            self.download_label.setToolTip("Checks .crdownload, .part and .download files in Downloads. Progress percentages are unavailable.")
            self.download_button.setText(f"Downloads · {len(active)}" if active else "Downloads")
            self.download_button.setToolTip(self.download_label.text())
        except OSError:
            self.download_label.setText("Downloads folder could not be read")

    def open_path(self, path):
        try:
            os.startfile(str(path))
        except OSError:
            self.notify("Folder unavailable: " + str(path))

    def choose_files(self):
        self.menu_open = True
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose files for LocalSend")
        self.menu_open = False
        self.add_files(paths)

    def choose_folder(self):
        self.menu_open = True
        path = QFileDialog.getExistingDirectory(self, "Choose a folder for LocalSend")
        self.menu_open = False
        if path:
            self.add_files([path])

    def add_files(self, paths):
        for path in paths:
            p = Path(path)
            if p.exists() and str(p.resolve()) not in self.files:
                self.files.append(str(p.resolve()))
        self.update_files()

    def update_files(self):
        self.file_list.clear()
        for path in self.files:
            item = QListWidgetItem(Path(path).name)
            item.setToolTip(path)
            self.file_list.addItem(item)
        self.file_list.setVisible(bool(self.files))
        self.drop_target.setVisible(not self.files)
        count = len(self.files)
        self.transfer_status.setText(f"{count} {'item' if count == 1 else 'items'} ready. Choose a device in LocalSend." if count else "Files and folders are supported.")
        self.file_count.setText(str(len(self.files)))
        self.send_button.setEnabled(bool(self.files) and bool(self.localsend))

    def clear_files(self):
        self.files.clear()
        self.update_files()

    def send_files(self):
        try:
            handoff(self.localsend, self.files)
            self.transfer_status.setText("Opened in LocalSend. Choose the receiving device there.")
            self.notify("Choose a recipient in LocalSend")
        except (OSError, ValueError) as exc:
            self.transfer_status.setText(str(exc))

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()
            self.tabs.setCurrentIndex(3)
            self.expand(True)
            self.leave_timer.stop()
            self.transfer_status.setText("Drop to add files to the LocalSend queue.")

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add_files([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])
        event.acceptProposedAction()
        self.tabs.setCurrentIndex(3)
        self.pinned = True
        self.expand(True)

    def open_menu(self):
        menu = QMenu(self)
        pin = menu.addAction("Pin panel")
        pin.setCheckable(True); pin.setChecked(self.pinned)
        pin.triggered.connect(self.set_pinned)
        screens = menu.addMenu("Monitor")
        for screen in QApplication.screens():
            g = screen.geometry()
            action = screens.addAction(f"{screen.name()} · {g.width()}×{g.height()}")
            action.setCheckable(True); action.setChecked(screen == self.screen_target())
            action.triggered.connect(lambda checked=False, name=screen.name(): self.set_screen(name))
        spacing = menu.addMenu("Distance from top")
        for offset in (0, 14, 32, 64):
            action = spacing.addAction(f"{offset} px")
            action.triggered.connect(lambda checked=False, value=offset: self.set_offset(value))
        for key, text in (("edge_bar", "Collapse to a top edge line"), ("glass", "Glassmorphism · Windows blur"),
                          ("fullscreen_hide", "Hide during fullscreen"), ("clipboard", "Clipboard preview (no history)")):
            action = menu.addAction(text)
            action.setCheckable(True); action.setChecked(self.store.data[key])
            action.triggered.connect(lambda value, k=key: self.set_option(k, value))
        colors = menu.addMenu("Edge bar color")
        for name, color in (("White (default)", "#ffffff"), ("Mint", "#55e6a5"), ("Blue", "#80c7ff"),
                            ("Amber", "#ffd166"), ("Pink", "#ff819b"), ("Lilac", "#c3abff")):
            action = colors.addAction(name)
            action.setCheckable(True)
            action.setChecked(self.store.data["bar_color"].lower() == color)
            action.triggered.connect(lambda checked=False, value=color: self.set_bar_color(value))
        colors.addAction("Custom…", self.choose_bar_color)
        startup = menu.addAction("Run at Windows sign-in")
        startup.setCheckable(True); startup.setChecked(native.startup_enabled())
        startup.triggered.connect(self.toggle_startup)
        menu.addSeparator()
        menu.addAction("Open LocalSend", self.open_localsend)
        menu.addAction("Choose LocalSend location…", self.locate_localsend)
        menu.addAction("Open project folder", lambda: self.open_path(Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent))
        menu.addAction("Hide · Ctrl+Alt+D", self.manual_toggle)
        menu.addAction("Quit", self.quit)
        self.menu_open = True
        menu.exec(self.mapToGlobal(self.more.geometry().bottomLeft()))
        self.menu_open = False

    def set_pinned(self, value):
        self.pinned = value
        self.store.data["pinned"] = value
        self.save()
        self.expand(value)

    def set_screen(self, name):
        self.screen_name = name
        self.store.data["screen"] = name
        self.save(); self.reposition()

    def set_offset(self, value):
        self.store.data["offset"] = value
        self.save(); self.reposition()

    def set_option(self, key, value):
        self.store.data[key] = value
        if key == "clipboard" and not value:
            self.toast_until = 0
            self.summary.setToolTip("Sandzh Island")
        self.save()
        if key in ("edge_bar", "glass"):
            self.reposition()
            self.apply_material()

    def toggle_startup(self, enabled):
        try:
            executable = sys.executable
            source = None if getattr(sys, "frozen", False) else str(Path(__file__).resolve())
            if source and Path(executable).name.lower() == "python.exe":
                executable = str(Path(executable).with_name("pythonw.exe"))
            native.set_startup(enabled, native.startup_command(executable, source))
        except OSError:
            self.notify("Startup settings could not be changed.")

    def set_bar_color(self, value):
        self.store.data["bar_color"] = QColor(value).name()
        self.save()
        self.update()

    def choose_bar_color(self):
        self.menu_open = True
        color = QColorDialog.getColor(QColor(self.store.data["bar_color"]), self, "Edge bar color",
                                      QColorDialog.ColorDialogOption.DontUseNativeDialog)
        self.menu_open = False
        if color.isValid():
            self.set_bar_color(color.name())

    def locate_localsend(self):
        folder = str(Path(self.localsend).parent) if self.localsend else os.environ.get("PROGRAMFILES", "C:/Program Files")
        path, _ = QFileDialog.getOpenFileName(self, "Choose localsend_app.exe", folder, "Applications (*.exe)")
        if path:
            self.localsend = path
            self.store.data["localsend"] = path
            self.save()
            self.localsend_label.setText("LocalSend connected")
            self.update_files()

    def open_localsend(self):
        if self.localsend:
            try:
                subprocess.Popen([self.localsend], cwd=str(Path(self.localsend).parent), shell=False,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            except OSError:
                self.notify("LocalSend could not be opened. Choose its app location again.")
        else:
            self.locate_localsend()

    def quit(self):
        self.refresh_timer.stop(); self.download_timer.stop()
        self.sensor_timer.stop()
        self.sensor_worker.stop()
        self.media_process.kill(); self.media_process.waitForFinished(1500)
        for identifier in self.registered_hotkeys:
            native.user32.UnregisterHotKey(None, identifier)
        QApplication.instance().removeNativeEventFilter(self.hotkeys)
        self.audio.close()
        self.tray.hide()
        QApplication.quit()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Sandzh Island")
    app.setOrganizationName("Sandzh")
    app.setQuitOnLastWindowClosed(False)
    check_output = Path(sys.argv[sys.argv.index("--self-check") + 1]).resolve() if "--self-check" in sys.argv else None
    lock = QLockFile(str(Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.TempLocation)) / "SandIsland-session.lock"))
    if check_output is None and not lock.tryLock(100):
        QMessageBox.information(None, "Sandzh Island", "Sandzh Island is already running. Open it from the tray icon or press Ctrl+Alt+Space.")
        return 0
    data_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SandIsland"
    data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(data_dir / "error.log"), level=logging.ERROR)
    def exception_hook(kind, value, tb):
        logging.error("Application error", exc_info=(kind, value, tb))
    sys.excepthook = exception_hook
    if check_output:
        check_output.mkdir(parents=True, exist_ok=True)
    island = Island(Store(check_output / "check-settings.json") if check_output else None)
    island.show()
    if check_output:
        def capture_check():
            idle_sensor_active = island.sensor_worker.active
            island.pinned = True
            island.expand(True)
            def finish_check():
                report = {"status": "passed", "font": QFontInfo(island.media_title.font()).family(),
                          "heading_style": QFontInfo(island.media_title.font()).styleName(),
                          "window": [island.width(), island.height()],
                          "media_api": island.media.get("available", False),
                          "volume": island.audio.read(), "localsend_detected": bool(island.localsend),
                          "screens": len(QApplication.screens()), "frozen": bool(getattr(sys, "frozen", False)),
                          "gpu": island.gpu_data, "glass": island.glass_applied,
                          "idle_gpu_sampling": idle_sensor_active,
                          "cpu_clock_mhz": getattr(island, "cpu_frequency", None)}
                if report["font"] != interface_fonts()[1] or report["window"] != [456, PAGE_HEIGHTS[0]]:
                    report["status"] = "failed"
                def check_bounds():
                    expected_native = (round(island.width() * island.devicePixelRatioF()),
                                       round(island.height() * island.devicePixelRatioF()))
                    actual_native = native.window_size(island.winId())
                    if actual_native != expected_native:
                        report["status"] = "failed"
                        report.setdefault("native_mismatch", []).append([island.tabs.currentIndex(), actual_native, expected_native])
                    controls = [island.tabs.tabBar()]
                    if island.tabs.currentIndex() == 0:
                        controls += [value for value, _ in island.metrics.values()]
                    elif island.tabs.currentIndex() == 1:
                        controls += [island.volume, *island.media_buttons]
                    elif island.tabs.currentIndex() == 3:
                        controls += [island.send_button, island.localsend_label]
                    for control in controls:
                        bounds = QRect(control.mapTo(island, control.rect().topLeft()), control.size())
                        if not island.rect().contains(bounds):
                            report["status"] = "failed"
                            report.setdefault("clipped", []).append([island.tabs.currentIndex(), control.objectName(), list(bounds.getRect())])
                check_bounds()
                def snap(name):
                    g = island.geometry()
                    origin = island.screen_target().geometry().topLeft()
                    island.screen_target().grabWindow(0, g.x() - origin.x(), g.y() - origin.y(), g.width(), g.height()).save(str(check_output / name))
                snap("packaged-window.png")
                def finish():
                    (check_output / "packaged-check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                    island.quit()
                if "--capture-all" in sys.argv:
                    captures = [(1, "media.png"), (2, "focus.png"), (3, "transfer.png"), (4, "tasks.png")]
                    report["panel_sizes"] = [[island.width(), island.height()]]
                    def next_capture():
                        if not captures:
                            island.expand(False)
                            QTimer.singleShot(350, lambda: (snap("edge-bar.png"), finish()))
                            return
                        index, name = captures.pop(0)
                        island.tabs.setCurrentIndex(index)
                        def record():
                            report["panel_sizes"].append([island.width(), island.height()])
                            check_bounds()
                            snap(name)
                            next_capture()
                        QTimer.singleShot(400, record)
                    next_capture()
                else:
                    finish()
            QTimer.singleShot(1000, finish_check)
        idle_seconds = int(sys.argv[sys.argv.index("--idle-seconds") + 1]) if "--idle-seconds" in sys.argv else 6
        QTimer.singleShot(max(6, min(60, idle_seconds)) * 1000, capture_check)
    result = app.exec()
    lock.unlock()
    return result


if __name__ == "__main__":
    sys.exit(main())
