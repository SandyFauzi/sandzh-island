"""Small native Qt drawings used by the activity panels."""
from functools import lru_cache

from PyQt6.QtCore import QByteArray, QBuffer, QIODevice, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QLabel, QProgressBar, QSizePolicy, QVBoxLayout

import native


@lru_cache(maxsize=64)
def symbol(name, color):
    pixmap = QPixmap(96, 96)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(4, 4)
    painter.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if name == "activity":
        trace = QPainterPath()
        trace.moveTo(2, 13)
        for x, y in ((7, 13), (10, 5), (14, 19), (17, 11), (22, 11)):
            trace.lineTo(x, y)
        painter.drawPath(trace)
    elif name == "wave":
        for x, height in ((3, 4), (7, 10), (11, 18), (15, 12), (19, 7), (22, 3)):
            painter.drawLine(x, 12 - height // 2, x, 12 + height // 2)
    elif name == "timer":
        painter.drawEllipse(QRectF(4.5, 5.5, 15, 15))
        painter.drawLine(10, 2, 14, 2)
        painter.drawLine(18, 5, 20, 7)
        painter.drawLine(12, 13, 15, 9)
    elif name == "share":
        for size in (18, 12, 6):
            inset = (24 - size) / 2
            painter.drawArc(QRectF(inset, inset - 1, size, size), -47 * 16, 274 * 16)
        path = QPainterPath()
        path.moveTo(12, 13)
        path.lineTo(16, 20)
        path.lineTo(8, 20)
        path.closeSubpath()
        painter.fillPath(path, QColor(color))
    elif name == "tasks":
        for y in (6, 12, 18):
            painter.drawEllipse(QRectF(3, y - 1.2, 2.4, 2.4))
            painter.drawLine(9, y, 20, y)
    elif name == "music":
        painter.drawLine(9, 6, 9, 17)
        painter.drawLine(9, 6, 19, 4)
        painter.drawLine(9, 8, 19, 6)
        painter.drawLine(19, 4, 19, 15)
        painter.setBrush(QColor(color))
        painter.drawEllipse(QRectF(4, 16, 5, 3.5))
        painter.drawEllipse(QRectF(14, 14, 5, 3.5))
    painter.end()
    return QIcon(pixmap)


def symbol_tile(name, color, size, artwork=False):
    tile = QLabel()
    tile.setFixedSize(size, size)
    tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
    background = ("qlineargradient(x1:0, y1:0, x2:0.75, y2:1, stop:0 #ffac52, "
                  "stop:0.48 #ff637a, stop:1 #ac5cde)" if artwork else
                  f"rgba({QColor(color).red()}, {QColor(color).green()}, {QColor(color).blue()}, 34)")
    tile.setStyleSheet(f"QLabel {{background: {background}; border-radius: {round(size * .29)}px;}}")
    glyph = symbol(name, "#ffffff" if artwork else color)
    tile.setPixmap(glyph.pixmap(QSize(round(size * .63), round(size * .63)), tile.devicePixelRatioF()))
    return tile


def album_cover(encoded, side, ratio):
    if not encoded or len(encoded) > 700000:
        return None
    buffer = QBuffer()
    buffer.setData(QByteArray.fromBase64(encoded.encode("ascii")))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 4096**2:
        return None
    pixels = max(1, round(side * ratio))
    reader.setScaledSize(size.scaled(QSize(pixels, pixels), Qt.AspectRatioMode.KeepAspectRatio))
    cover = reader.read()
    if cover.isNull():
        return None
    result = QPixmap(pixels, pixels)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    crop = min(cover.width(), cover.height())
    bounds = QRectF(0, 0, pixels, pixels)
    clip = QPainterPath()
    clip.addRoundedRect(bounds, pixels * .22, pixels * .22)
    painter.setClipPath(clip)
    painter.drawImage(bounds, cover, QRectF((cover.width()-crop)/2, (cover.height()-crop)/2, crop, crop))
    painter.end()
    result.setDevicePixelRatio(ratio)
    return result


class SingleLine(QLabel):
    """Keep long titles on one line, including while the capsule changes width."""
    def __init__(self, text="", kind=""):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setObjectName(kind)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.full_text = ""
        self.setText(text)

    def setText(self, text):
        if text != self.full_text:
            self.full_text = text
            self.setToolTip(text)
            self.setAccessibleName(text)
            self.fit()

    def fit(self):
        super().setText(self.fontMetrics().elidedText(
            self.full_text, Qt.TextElideMode.ElideRight, self.contentsRect().width()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()


class ActivityDial(QProgressBar):
    """One measured quantity, one arc. Labels use normal Qt font metrics."""
    def __init__(self, caption, reading, color, diameter):
        super().__init__()
        self.color = QColor(color)
        self.diameter = diameter
        self.setRange(0, 100)
        self.setTextVisible(False)
        self.setFixedHeight(diameter)
        self.setAccessibleName(caption.text())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(0)
        layout.addStretch()
        for child in (reading, caption):
            child.setAlignment(Qt.AlignmentFlag.AlignCenter)
            child.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            layout.addWidget(child)
        layout.addStretch()
        self.motion = QPropertyAnimation(self, b"value", self)
        self.motion.setDuration(210 if native.animations_enabled() else 0)
        self.motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.target_value = -1

    def setValue(self, value):
        target = max(0, min(100, int(value))) if value is not None else -1
        if target == self.target_value:
            return
        self.target_value = target
        self.motion.stop()
        if target < 0:
            self.reset()
        elif self.isVisible() and self.value() >= 0 and self.motion.duration():
            self.motion.setStartValue(self.value())
            self.motion.setEndValue(target)
            self.motion.start()
        else:
            super().setValue(target)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.diameter) - 12
        bounds = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        pen = QPen(self.color.darker(410), 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(bounds, 225 * 16, -270 * 16)
        if self.diameter >= 140:
            painter.save()
            painter.translate(bounds.center())
            painter.rotate(-135)
            painter.setPen(QPen(QColor("#775b37"), 1))
            for tick in range(31):
                outer = round(side / 2) - 7
                painter.drawLine(0, -outer, 0, -outer + (4 if tick % 5 == 0 else 2))
                painter.rotate(9)
            painter.restore()
        if self.value() > 0:
            gradient = QLinearGradient(bounds.bottomLeft(), bounds.topRight())
            gradient.setColorAt(0, self.color.darker(122))
            gradient.setColorAt(1, self.color.lighter(122))
            pen.setBrush(gradient)
            painter.setPen(pen)
            painter.drawArc(bounds, 225 * 16, round(-270 * 16 * self.value() / 100))


class BatteryGlyph(QLabel):
    def __init__(self):
        super().__init__()
        self.setFixedSize(28, 15)
        self.charge = None
        self.plugged = False

    def set_charge(self, charge, plugged):
        if (charge, plugged) != (self.charge, self.plugged):
            self.charge, self.plugged = charge, plugged
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#84848b"), 1.2))
        painter.drawRoundedRect(QRectF(1, 2, 22, 11), 3, 3)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#84848b"))
        painter.drawRoundedRect(QRectF(24.5, 5.5, 2, 4), 1, 1)
        if self.charge:
            color = "#39df83" if self.plugged else "#ff675e" if self.charge <= 20 else "#f4f4f6"
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(QRectF(3, 4, 18 * self.charge / 100, 7), 1.5, 1.5)
