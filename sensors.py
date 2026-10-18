"""Read-only NVML sampling, active only while the hardware panel is visible."""
import ctypes as C
import os
from pathlib import Path
import threading

from PyQt6.QtCore import QThread, pyqtSignal


class Utilization(C.Structure):
    _fields_ = [("gpu", C.c_uint), ("memory", C.c_uint)]


class Memory(C.Structure):
    _fields_ = [("total", C.c_ulonglong), ("free", C.c_ulonglong), ("used", C.c_ulonglong)]


class Nvidia:
    def __init__(self):
        self.lib = None
        self.device = C.c_void_p()
        dll = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/nvml.dll"
        try:
            lib = C.CDLL(str(dll))
            if lib.nvmlInit_v2() != 0:
                return
            if lib.nvmlDeviceGetHandleByIndex_v2(0, C.byref(self.device)) != 0:
                lib.nvmlShutdown()
                return
            self.lib = lib
        except (OSError, AttributeError):
            pass

    def read(self):
        if not self.lib:
            return {"available": False}
        device, lib = self.device, self.lib
        name = C.create_string_buffer(96)
        lib.nvmlDeviceGetName(device, name, len(name))
        data = {"available": True, "name": name.value.decode("utf-8", errors="replace")}
        for field, method, arg in (("temperature", "nvmlDeviceGetTemperature", 0),
                                    ("clock", "nvmlDeviceGetClockInfo", 0),
                                    ("memory_clock", "nvmlDeviceGetClockInfo", 2)):
            value = C.c_uint()
            code = getattr(lib, method)(device, arg, C.byref(value))
            data[field] = value.value if code == 0 else None
        util, memory = Utilization(), Memory()
        if lib.nvmlDeviceGetUtilizationRates(device, C.byref(util)) == 0:
            data["load"] = util.gpu
        if lib.nvmlDeviceGetMemoryInfo(device, C.byref(memory)) == 0:
            data["memory_used"] = memory.used
            data["memory_total"] = memory.total
        return data

    def close(self):
        if self.lib:
            self.lib.nvmlShutdown()
            self.lib = None


class SensorWorker(QThread):
    sample = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.active = False
        self.stopping = False
        self.wake = threading.Event()

    def set_active(self, active):
        if self.active != active:
            self.active = active
            self.wake.set()

    def run(self):
        gpu = None
        try:
            while not self.stopping:
                self.wake.clear()
                if self.active:
                    if gpu is None:
                        gpu = Nvidia()
                    self.sample.emit(gpu.read())
                    self.wake.wait(2)
                else:
                    if gpu:
                        gpu.close()
                        gpu = None
                    self.wake.wait()
        finally:
            if gpu:
                gpu.close()

    def stop(self):
        self.stopping = True
        self.wake.set()
        self.wait(4000)
