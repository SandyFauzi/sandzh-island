"""Reminders: a circle to tick, a text to change, a last row for a new one."""

from __future__ import annotations

from typing import Callable, Dict

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QWidget

import look
from look import DARK as theme
from parts import RoundButton, RoundCheck, Symbol, Tile

from .base import Page, RowList

_MOST = 100
_LONGEST = 200


class TaskText(QLineEdit):
    """A text that is changed in place. Escape takes the change back."""

    left = pyqtSignal()

    def __init__(self, text: str = ""):
        super().__init__(text)
        self.setFont(look.font(14))
        self.setMaxLength(_LONGEST)
        self.setFrame(False)
        self._before = text

    def focusInEvent(self, event) -> None:
        self._before = self.text()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        if event.reason() != Qt.FocusReason.PopupFocusReason:
            self.setCursorPosition(0)
            self.left.emit()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.setText(self._before)
            self.clearFocus()
            return
        super().keyPressEvent(event)


class TaskRow(QWidget):
    def __init__(self, task: Dict, on_change: Callable[[], None], on_remove: Callable[[], None]):
        super().__init__()
        self.task = task
        self._on_change = on_change
        self._on_remove = on_remove
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(11)
        self.check = RoundCheck(f"Done: {task['text']}", task["done"])
        self.check.toggled.connect(self._tick)
        self.text = TaskText(task["text"])
        self.text.setAccessibleName("Reminder")
        self.text.setCursorPosition(0)
        self.text.returnPressed.connect(self.text.clearFocus)
        self.text.left.connect(self._keep_text)
        self.remove = RoundButton("close", f"Delete {task['text']}", on_remove, 24, 13)
        self.remove.colour = theme.soft
        row.addWidget(self.check)
        row.addWidget(self.text, 1)
        row.addWidget(self.remove)
        self._show_state()

    def _show_state(self) -> None:
        font = look.QFont(look.font(14))
        font.setStrikeOut(self.task["done"])
        self.text.setFont(font)
        self.text.setStyleSheet(f"color: {theme.faint if self.task['done'] else theme.text};")

    def _tick(self, done: bool) -> None:
        self.task["done"] = done
        self._show_state()
        self._on_change()

    def _keep_text(self) -> None:
        text = self.text.text().strip()
        if not text:
            self._on_remove()
        elif text != self.task["text"]:
            self.task["text"] = text
            self._on_change()


class TasksPage(Page):
    symbol = "tasks"
    word = "Tasks"

    def __init__(self, island):
        super().__init__(island)
        self.tasks = island.store.data["tasks"]
        self.add_title("Reminders")
        self.list = RowList(40, 6, 35)
        self.column.addWidget(self.list)
        entry = Tile(padding=(14, 0, 14, 0))
        entry.setFixedHeight(44)
        row = QHBoxLayout()
        row.setSpacing(13)
        row.addWidget(Symbol("plus", theme.link, 22))
        self.entry = QLineEdit()
        self.entry.setFont(look.font(14))
        self.entry.setFrame(False)
        self.entry.setMaxLength(_LONGEST)
        self.entry.setPlaceholderText("New reminder")
        self.entry.setAccessibleName("New reminder")
        palette = self.entry.palette()
        palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(theme.soft))
        self.entry.setPalette(palette)
        self.entry.returnPressed.connect(self.add)
        row.addWidget(self.entry, 1)
        entry.box.addLayout(row)
        self.column.addWidget(entry)
        self.column.addSpacing(6)
        self.show_tasks()

    def add(self) -> None:
        text = self.entry.text().strip()
        if not text:
            return
        if len(self.tasks) >= _MOST:
            self.island.notify(f"The list is full with {_MOST} reminders")
            return
        self.tasks.append({"text": text, "done": False})
        self.entry.clear()
        self.save()
        self.show_tasks()
        self.list.show_last()

    def remove(self, task: Dict) -> None:
        if task in self.tasks:
            self.tasks.remove(task)
            self.save()
            look.later(self.show_tasks)

    def save(self) -> None:
        self.island.store.data["tasks"] = self.tasks
        self.island.save()
        self._show_count()

    def show_tasks(self) -> None:
        self.list.fill(TaskRow(task, self.save, lambda task=task: self.remove(task)) for task in self.tasks)
        self.list.setVisible(bool(self.tasks))
        self._show_count()
        self.island.fit_page()

    def _show_count(self) -> None:
        open_tasks = sum(1 for task in self.tasks if not task["done"])
        if not self.tasks:
            self.title.setText("Reminders")
        else:
            self.title.setText("All done" if open_tasks == 0 else "1 reminder" if open_tasks == 1 else f"{open_tasks} reminders")
