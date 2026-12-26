"""Changes files into other formats, with the engine of Sandzh Convert."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, Iterable, List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QButtonGroup, QFileDialog, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

import look
from converter import Converter
from look import DARK as theme
from parts import Bar, Chip, Elided, Flow, PushButton, Symbol, Tile

from .base import MARGIN, WIDTH, DropField, Page

_TALLEST = 292


class Batch(Tile):
    """All files of one kind with the formats that fit."""

    def __init__(self, batch: Dict):
        super().__init__(padding=(14, 12, 14, 14))
        self.kind = batch["kind"]
        self.files: List[str] = batch["files"]
        self.target = batch["best"]
        self._notes = {target["id"]: target["note"] for target in batch["targets"]}
        self.box.setSpacing(11)

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(Symbol(self.kind, theme.soft, 20))
        count = len(self.files)
        name = Path(self.files[0]).name if count == 1 else f"{count} {batch['label']}"
        head.addWidget(Elided(name, 13, weight=look.MEDIUM, cut=Qt.TextElideMode.ElideMiddle), 1)
        self.note = look.label(self._notes[self.target], 12, theme.soft)
        head.addWidget(self.note)
        self.box.addLayout(head)

        chips = QWidget()
        flow = Flow(6)
        flow.setContentsMargins(0, 0, 0, 0)
        chips.setLayout(flow)
        self.chips = QButtonGroup(self)
        for target in batch["targets"]:
            chip = Chip(target["label"], target["note"])
            chip.setChecked(target["id"] == self.target)
            chip.clicked.connect(lambda _checked, target=target["id"]: self.choose(target))
            self.chips.addButton(chip)
            flow.addWidget(chip)
        self.box.addWidget(chips)

    def choose(self, target: str) -> None:
        self.target = target
        self.note.setText(self._notes[target])

    def group(self) -> Dict:
        return {"kind": self.kind, "files": self.files, "target": self.target}


class ConvertPage(Page):
    symbol = "convert"
    word = "Convert"

    def __init__(self, island):
        super().__init__(island)
        self.files: List[str] = []
        self.batches: List[Batch] = []
        self.outputs: List[str] = []
        self.share = 0.0
        self.is_converting = False
        self.converter = Converter(self)
        self.converter.described.connect(self._show_batches)
        self.converter.progress.connect(self._show_progress)
        self.converter.finished.connect(self._show_end)
        self.converter.failed.connect(self._show_failure)

        self.add_title("Convert")
        self.field = DropField("convert", "Drop files here", "or click to choose them", self.choose_files, 176)
        self.column.addWidget(self.field)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.column.addWidget(self.scroll)
        self.bar = Bar("Progress", theme.accent)
        self.column.addWidget(self.bar)
        self.status = look.label("", 13, theme.soft, wrap=True)
        self.status.setContentsMargins(4, 0, 4, 0)
        self.column.addWidget(self.status)
        self.column.addWidget(self._buttons())
        self.column.addSpacing(6)
        self.clear()

    def _buttons(self) -> QWidget:
        self.buttons = QWidget()
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.clear_button = PushButton("Clear", self.clear)
        self.window_button = PushButton("More Options", self._open_window)
        self.folder_button = PushButton("Show in Folder", self.show_folder)
        self.stop_button = PushButton("Cancel", self._cancel)
        self.convert_button = PushButton("Convert", self.convert, True)
        for button in (self.clear_button, self.window_button, self.folder_button):
            row.addWidget(button)
        row.addStretch()
        row.addWidget(self.stop_button)
        row.addWidget(self.convert_button)
        return self.buttons

    # ------------------------------------------------------------------ files

    def choose_files(self) -> None:
        with self.island.staying_open():
            paths, _ = QFileDialog.getOpenFileNames(self.island, "Choose files to convert")
        self.add(paths)

    def add(self, paths: Iterable[str]) -> None:
        if self.is_converting:
            return
        if self.outputs:
            # The last job is finished, so new files begin a new one.
            self.files = []
        known = set(self.files)
        new = [str(Path(path).resolve()) for path in paths if Path(path).exists()]
        self.files += [path for path in new if path not in known]
        if not self.files:
            return
        self.outputs = []
        self.status.setText("Looking at the files…")
        self.converter.describe(self.files)
        self._arrange()

    def clear(self) -> None:
        self.converter.stop()
        self.files = []
        self.outputs = []
        self._fill([])
        self.status.setText("")
        self._arrange()

    def _fill(self, batches: List[Dict]) -> None:
        self.batches = [Batch(batch) for batch in batches]
        inside = QWidget()
        inside.setObjectName("inside")
        column = QVBoxLayout(inside)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        for batch in self.batches:
            column.addWidget(batch)
        column.addStretch()
        self.scroll.setWidget(inside)
        height = sum(batch.box.totalHeightForWidth(WIDTH - 2 * MARGIN) + 8 for batch in self.batches)
        self.scroll.setFixedHeight(min(_TALLEST, max(0, height - 8)))

    def _show_batches(self, batches: List[Dict]) -> None:
        self._fill(batches)
        self.status.setText("" if batches else "There are no files in this folder.")
        self._arrange()

    # ---------------------------------------------------------------- convert

    def convert(self) -> None:
        if not self.batches or self.is_converting:
            return
        self.is_converting = True
        self.outputs = []
        self.share = 0.0
        self.bar.set_share(0)
        self.status.setText("Starting…")
        self.stop_button.setEnabled(True)
        self._arrange()
        self.converter.convert([batch.group() for batch in self.batches])

    def _cancel(self) -> None:
        self.stop_button.setEnabled(False)
        self.status.setText("Stopping…")
        self.converter.cancel()

    def _show_progress(self, share: float, finished: int, count: int, text: str) -> None:
        self.share = share
        self.bar.set_share(share)
        if self.stop_button.isEnabled():
            self.status.setText(text if count == 1 else f"{min(finished + 1, count)} of {count}: {text}")
        self.island.show_activity()

    def _show_end(self, results: List[Dict]) -> None:
        self.is_converting = False
        self.outputs = [output for result in results for output in result["outputs"]]
        good = sum(1 for result in results if result["outputs"])
        errors = [result for result in results if result["error"] and result["error"] != "Cancelled"]
        lines = []
        if good:
            lines.append(f"{Path(self.outputs[0]).name} is ready." if good == len(results) == 1 else f"{good} of {len(results)} converted.")
        if errors:
            lines.append(f"{Path(errors[0]['sources'][0]).name}: {errors[0]['error']}")
        self.status.setText(" ".join(lines) or "Cancelled")
        self._arrange()
        if lines:
            title = "Converted" if not errors else "Not every file could be converted"
            self.island.conversion_ended(title, lines[-1] if errors else lines[0], bool(self.outputs), bool(errors))

    def _show_failure(self, text: str) -> None:
        self.is_converting = False
        self.status.setText(text)
        self._arrange()

    def _arrange(self) -> None:
        """Shows what belongs to the present step."""
        has_files = bool(self.files)
        # While new files are looked at, the list below does not have them yet.
        is_ready = bool(self.batches) and not self.converter.is_working()
        self.field.setVisible(not has_files)
        self.scroll.setVisible(bool(self.batches))
        self.scroll.setEnabled(not self.is_converting)
        self.bar.setVisible(self.is_converting)
        self.buttons.setVisible(has_files)
        self.clear_button.setVisible(not self.is_converting)
        self.window_button.setVisible(is_ready and not self.outputs)
        self.folder_button.setVisible(bool(self.outputs))
        self.stop_button.setVisible(self.is_converting)
        self.convert_button.setVisible(not self.is_converting)
        self.convert_button.setEnabled(is_ready)
        self.convert_button.setText("Convert Again" if self.outputs else "Convert")
        self.status.setVisible(bool(self.status.text()))
        self.title.setText("Convert" if not has_files else "Converting" if self.is_converting else
                           "1 file" if len(self.files) == 1 else f"{len(self.files)} files")
        self.island.show_activity()
        self.island.fit_page()

    # ---------------------------------------------------------------- windows

    def _open_window(self) -> None:
        if self.converter.open_window(self.files):
            self.clear()
        else:
            self._show_failure("Sandzh Convert was not found on this computer.")

    def show_folder(self) -> None:
        subprocess.Popen(f'explorer /select,"{self.outputs[0]}"')
