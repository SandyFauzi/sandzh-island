"""What every page has in common."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable

from PyQt6.QtCore import QMimeDatabase, Qt
from PyQt6.QtWidgets import QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

import look
from look import DARK as theme
from parts import Elided, Hairline, Pressable, Symbol, Tile, draw_focus, painter_for

WIDTH = 440
MARGIN = 16
# Room for the two round buttons in the upper right corner of the panel.
CORNER = 76


class Page(QWidget):
    symbol = "gauge"
    word = "Page"

    def __init__(self, island):
        super().__init__()
        self.island = island
        self.setAccessibleName(self.word)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(MARGIN, 0, MARGIN, 0)
        self.column.setSpacing(10)

    def add_title(self, text: str) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(4, 15, CORNER, 0)
        self.title = Elided(text, 22, weight=look.BOLD)
        self.title.setFixedHeight(32)
        row.addWidget(self.title)
        self.column.addLayout(row)

    def wanted_height(self) -> int:
        self.column.activate()
        if self.column.hasHeightForWidth():
            return self.column.totalHeightForWidth(WIDTH)
        return self.column.totalSizeHint().height()

    def refresh(self) -> None:
        """Called every second while the page is open."""


class DropField(Pressable):
    """Waits for files. A click opens the file dialog."""

    def __init__(self, symbol: str, title: str, note: str, action: Callable[[], None], height: int = 150):
        super().__init__(title, action)
        self._symbol = symbol
        self._note = note
        self.setAccessibleDescription(note)
        self.setToolTip("")
        self.setFixedHeight(height)

    def paintEvent(self, _event) -> None:
        from PyQt6.QtCore import QPointF, QRectF
        from PyQt6.QtGui import QColor

        import icons

        painter = painter_for(self)
        area = QRectF(self.rect())
        painter.fillPath(look.smooth_rect(area, 18), QColor(theme.control if self.underMouse() else theme.tile))
        side = 38
        top = (self.height() - side - 52) / 2
        painter.drawPixmap(QPointF((self.width() - side) / 2, top), icons.pixmap(self._symbol, theme.text, side, 2.0))
        painter.setFont(look.font(15, look.MEDIUM))
        painter.setPen(QColor(theme.text))
        painter.drawText(QRectF(0, top + side + 9, self.width(), 21), Qt.AlignmentFlag.AlignCenter, self.accessibleName())
        painter.setFont(look.font(12))
        painter.setPen(QColor(theme.soft))
        painter.drawText(QRectF(0, top + side + 31, self.width(), 19), Qt.AlignmentFlag.AlignCenter, self._note)
        if self.hasFocus():
            draw_focus(painter, area, 18)


class RowList(Tile):
    """Rows below each other. After `most` rows the list scrolls."""

    def __init__(self, row_height: int, most: int, indent: int = 34):
        super().__init__(padding=(14, 4, 6, 4))
        self._row_height = row_height
        self._most = most
        self._indent = indent
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.box.addWidget(self.scroll)
        self.rows = []
        self.fill([])

    def fill(self, rows: Iterable[QWidget]) -> None:
        self.rows = list(rows)
        inside = QWidget()
        inside.setObjectName("inside")
        column = QVBoxLayout(inside)
        column.setContentsMargins(0, 0, 8, 0)
        column.setSpacing(0)
        for number, row in enumerate(self.rows):
            if number:
                column.addWidget(Hairline(self._indent))
            row.setFixedHeight(self._row_height)
            column.addWidget(row)
        column.addStretch()
        place = self.scroll.verticalScrollBar().value()
        self.scroll.setWidget(inside)
        self.scroll.verticalScrollBar().setValue(place)
        shown = min(self._most, len(self.rows))
        self.scroll.setFixedHeight(shown * self._row_height + max(0, shown - 1))

    def show_last(self) -> None:
        look.later(lambda: self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum()))


class FileRow(QWidget):
    """A file with its symbol, its name and a button that takes it out of the list."""

    def __init__(self, path: Path, on_remove: Callable[[], None]):
        super().__init__()
        from parts import RoundButton

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        row.addWidget(Symbol(symbol_of(path), theme.soft, 22))
        name = Elided(path.name, 13, cut=Qt.TextElideMode.ElideMiddle)
        name.setToolTip(str(path))
        row.addWidget(name, 1)
        self.remove = RoundButton("close", f"Remove {path.name}", on_remove, 24, 13)
        self.remove.colour = theme.soft
        row.addWidget(self.remove)


_types = QMimeDatabase()


def symbol_of(path: Path) -> str:
    if path.is_dir():
        return "folder"
    kind = _types.mimeTypeForFile(str(path), QMimeDatabase.MatchMode.MatchExtension).name()
    family = kind.split("/")[0]
    if family in ("image", "video", "audio", "font", "model"):
        return {"image": "picture", "audio": "sound"}.get(family, family)
    for part, symbol in (("spreadsheet", "table"), ("excel", "table"), ("csv", "table"), ("presentation", "slides"),
                         ("powerpoint", "slides"), ("zip", "archive"), ("compressed", "archive"), ("rar", "archive"),
                         ("subrip", "subtitle"), ("json", "data"), ("yaml", "data")):
        if part in kind:
            return symbol
    return "document"
