"""Collects files and gives them to LocalSend."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QVBoxLayout, QWidget

import look
from core import handoff
from look import DARK as theme

from parts import PushButton

from .base import DropField, FileRow, Page, RowList


class SendPage(Page):
    symbol = "send"
    word = "Send"

    def __init__(self, island):
        super().__init__(island)
        self.files: List[str] = []
        self.add_title("Send")
        self.field = DropField("send", "Drop files here", "or click to choose them", self.choose_files, 176)
        self.column.addWidget(self.field)
        self.list = RowList(42, 5)
        self.column.addWidget(self.list)
        self.status = look.label("", 13, theme.soft, wrap=True)
        self.status.setContentsMargins(4, 0, 4, 0)
        self.column.addWidget(self.status)
        self.column.addWidget(self._buttons())
        self.column.addSpacing(6)
        self.show_files()

    def _buttons(self) -> QWidget:
        self.buttons = QWidget()
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.add_button = PushButton("Add Files", self.choose_files)
        self.clear_button = PushButton("Clear", self.clear)
        self.send_button = PushButton("Send", self.send, True)
        row.addWidget(self.add_button)
        row.addWidget(self.clear_button)
        row.addStretch()
        row.addWidget(self.send_button)
        return self.buttons

    # ------------------------------------------------------------------ files

    def choose_files(self) -> None:
        with self.island.staying_open():
            paths, _ = QFileDialog.getOpenFileNames(self.island, "Choose files to send")
        self.add(paths)

    def add(self, paths: Iterable[str]) -> None:
        for path in paths:
            file = Path(path)
            if file.exists() and str(file.resolve()) not in self.files:
                self.files.append(str(file.resolve()))
        self.show_files()

    def remove(self, path: str) -> None:
        self.files.remove(path)
        # The pressed button must not disappear while Qt still handles the click.
        look.later(self.show_files)

    def clear(self) -> None:
        self.files.clear()
        self.show_files()

    def show_files(self) -> None:
        count = len(self.files)
        self.field.setVisible(count == 0)
        self.list.setVisible(count > 0)
        self.buttons.setVisible(count > 0)
        self.list.fill(FileRow(Path(path), lambda path=path: self.remove(path)) for path in self.files)
        self.title.setText("Send" if count == 0 else "1 item" if count == 1 else f"{count} items")
        self.send_button.setEnabled(bool(self.island.localsend))
        if not self.island.localsend:
            self.status.setText("LocalSend was not found. Choose its location in the menu at the top right.")
        else:
            self.status.setText("LocalSend opens and asks for the receiving device." if count else "")
        self.status.setVisible(bool(self.status.text()))
        self.island.fit_page()

    def send(self) -> None:
        try:
            handoff(self.island.localsend, self.files)
        except (OSError, ValueError) as err:
            self.status.setText(str(err))
            self.status.show()
            self.island.fit_page()
            return
        self.island.notify("Choose the receiving device in LocalSend")
