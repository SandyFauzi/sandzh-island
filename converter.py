"""Talks to Sandzh Convert, a program of its own that changes files into other formats.

It is started hidden for one question or one conversion and answers with lines
of JSON (see sandzh_convert/service.py there).
"""

from __future__ import annotations

import ctypes
import json
import sys
import winreg
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, pyqtSignal


def find_converter() -> Optional[Tuple[str, str]]:
    """Python and the program, as Sandzh Convert noted them when it was installed."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\SandzhConvert") as key:
            python = winreg.QueryValueEx(key, "Python")[0]
            program = winreg.QueryValueEx(key, "Program")[0]
    except OSError:
        return None
    if Path(python).is_file() and Path(program).is_file():
        return python, program
    return None


def _clean_environment() -> QProcessEnvironment:
    """The packed Island points Qt and Python to its own folder; other programs must not see that."""
    environment = QProcessEnvironment.systemEnvironment()
    for name in environment.keys():
        if name.startswith(("QT_", "QML", "_PYI", "_MEIPASS", "PYTHON")):
            environment.remove(name)
    own_folder = getattr(sys, "_MEIPASS", None)
    if own_folder:
        ctypes.windll.kernel32.SetDllDirectoryW(None)
        parts = [part for part in environment.value("PATH").split(";") if not part.startswith(own_folder)]
        environment.insert("PATH", ";".join(parts))
    return environment


class Converter(QObject):
    described = pyqtSignal(list)
    progress = pyqtSignal(float, int, int, str)
    finished = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._process: Optional[QProcess] = None
        self._rest = b""
        self._has_answer = False

    def is_working(self) -> bool:
        return self._process is not None

    def describe(self, files: List[str]) -> None:
        self._ask({"do": "describe", "files": files})

    def convert(self, groups: List[Dict]) -> None:
        self._ask({"do": "convert", "groups": groups})

    def cancel(self) -> None:
        if self._process is not None:
            self._process.write(b"cancel\n")

    def _ask(self, request: Dict) -> None:
        self.stop()
        place = find_converter()
        if place is None:
            self.failed.emit("Sandzh Convert was not found on this computer.")
            return
        python, program = place
        process = QProcess(self)
        process.setProcessEnvironment(_clean_environment())
        process.setProgram(python)
        process.setArguments(["-S", program, "--service"])
        process.readyReadStandardOutput.connect(self._read)
        process.finished.connect(self._ended)
        process.errorOccurred.connect(self._ended)
        self._process = process
        self._rest = b""
        self._has_answer = False
        process.start()
        process.write(json.dumps(request).encode("ascii") + b"\n")

    def _read(self) -> None:
        if self._process is None:
            return
        self._rest += bytes(self._process.readAllStandardOutput())
        while b"\n" in self._rest:
            line, self._rest = self._rest.split(b"\n", 1)
            try:
                answer = json.loads(line)
            except ValueError:
                continue
            if "progress" in answer:
                self.progress.emit(answer["progress"], answer["finished"], answer["count"], answer["text"])
            elif "batches" in answer:
                self._has_answer = True
                self._forget()
                self.described.emit(answer["batches"])
                return
            elif "done" in answer:
                self._has_answer = True
                self._forget()
                self.finished.emit(answer["done"])
                return

    def _ended(self, *_) -> None:
        if self.sender() is not self._process:
            return
        self._read()
        if self._process is not None and not self._has_answer:
            self._forget()
            self.failed.emit("Sandzh Convert stopped without a result. Its errors.log has the reason.")

    def _forget(self) -> None:
        """The program ends by itself after its answer."""
        process = self._process
        self._process = None
        if process is not None:
            process.finished.connect(process.deleteLater)

    def stop(self) -> None:
        """Ends the program and what it started. It removes unfinished files first."""
        process = self._process
        if process is None:
            return
        self._process = None
        process.write(b"cancel\n")
        if not process.waitForFinished(4000):
            process.kill()

    def open_window(self, files: List[str]) -> bool:
        place = find_converter()
        if place is None:
            return False
        python, program = place
        process = QProcess()
        process.setProcessEnvironment(_clean_environment())
        process.setProgram(python)
        process.setArguments(["-S", program, *files])
        return process.startDetached()[0]
