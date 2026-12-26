"""Small state objects, atomic settings, and the installed LocalSend handoff."""
import json
import math
import os
import re
from pathlib import Path
import shutil
import subprocess
import time

DEFAULTS = {"screen": "", "pinned": False, "clipboard": False,
            "fullscreen_hide": True, "offset": 14, "tasks": [], "localsend": "",
            "edge_bar": True, "activities": True, "glass": True, "bar_color": "#ffffff"}


class Store:
    def __init__(self, path=None):
        self.path = Path(path or Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SandIsland" / "settings.json")
        self.data = dict(DEFAULTS)
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(value, dict):
                for key, default in DEFAULTS.items():
                    if key in value and type(value[key]) is type(default):
                        self.data[key] = value[key]
            self.data["offset"] = max(0, min(150, self.data["offset"]))
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", self.data["bar_color"]):
                self.data["bar_color"] = DEFAULTS["bar_color"]
            self.data["tasks"] = [t for t in self.data["tasks"] if isinstance(t, dict)
                                  and isinstance(t.get("text"), str) and isinstance(t.get("done"), bool)][:100]
        except (OSError, ValueError):
            pass

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.path)


class FocusTimer:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.duration = 25 * 60
        self.remaining = self.duration
        self.deadline = None

    def seconds(self):
        return max(0, math.ceil(self.deadline - self.clock())) if self.deadline is not None else self.remaining

    def seconds_exactly(self):
        return max(0.0, self.deadline - self.clock()) if self.deadline is not None else float(self.remaining)

    def start(self):
        if self.deadline is None:
            self.deadline = self.clock() + (self.remaining or self.duration)

    def pause(self):
        self.remaining = self.seconds()
        self.deadline = None

    def reset(self, minutes=None):
        if minutes is not None:
            self.duration = max(1, min(180, int(minutes))) * 60
        self.remaining = self.duration
        self.deadline = None

    def completed(self):
        if self.deadline is not None and self.seconds() == 0:
            self.deadline = None
            self.remaining = 0
            return True
        return False


def find_localsend(configured=""):
    candidates = [Path(configured)] if configured else []
    found = shutil.which("localsend_app.exe")
    if found:
        candidates.append(Path(found))
    for root in [Path("S:/Apps"), Path(os.environ.get("PROGRAMFILES", "C:/Program Files")),
                 Path(os.environ.get("LOCALAPPDATA", "")) / "Programs"]:
        if root.exists():
            try:
                candidates.extend(root.glob("*LocalSend*/localsend_app.exe"))
                candidates.extend(root.glob("*localsend*/localsend_app.exe"))
            except OSError:
                pass
    return next((str(p.resolve()) for p in candidates if p.is_file() and p.suffix.lower() == ".exe"), "")


def localsend_command(executable, paths):
    exe = Path(executable)
    if not exe.is_file() or exe.suffix.lower() != ".exe":
        raise ValueError("LocalSend was not found. Choose its app location from the menu.")
    unique = list(dict.fromkeys(str(Path(p).resolve()) for p in paths))
    if not unique or any(not Path(p).exists() for p in unique):
        raise ValueError("Choose an existing local file or folder.")
    command = [str(exe.resolve()), *unique]
    if len(subprocess.list2cmdline(command)) > 30000:
        raise ValueError("Too many file paths. Drop the parent folder or split the selection.")
    return command


def handoff(executable, paths):
    # LocalSend's GUI accepts absolute paths directly, not the separate CLI's 'send' command.
    command = localsend_command(executable, paths)
    return subprocess.Popen(command, cwd=str(Path(executable).parent), shell=False,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
