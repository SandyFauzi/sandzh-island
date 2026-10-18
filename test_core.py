import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from core import FocusTimer, Store, handoff, localsend_command


class CoreTests(unittest.TestCase):
    def test_timer_pause_resume_and_completion_only_once(self):
        stamp = [100.0]
        timer = FocusTimer(lambda: stamp[0])
        timer.reset(1)
        timer.start()
        stamp[0] += 10.3
        self.assertEqual(timer.seconds(), 50)
        timer.pause()
        stamp[0] += 1000
        self.assertEqual(timer.seconds(), 50)
        timer.start()
        stamp[0] += 50
        self.assertTrue(timer.completed())
        self.assertFalse(timer.completed())
        timer.start()
        self.assertEqual(timer.seconds(), 60)

    def test_atomic_settings_roundtrip_and_untrusted_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            store = Store(path)
            store.data["tasks"] = [{"text": "Uji tugas", "done": False}]
            store.save()
            self.assertEqual(Store(path).data["tasks"], store.data["tasks"])
            path.write_text(json.dumps({"offset": 900, "clipboard": "true", "tasks": [None, {"text": 7}]}))
            data = Store(path).data
            self.assertEqual(data["offset"], 150)
            self.assertFalse(data["clipboard"])
            self.assertEqual(data["tasks"], [])
            path.write_text("{broken")
            self.assertEqual(Store(path).data["offset"], 14)

    def test_localsend_paths_are_separate_arguments_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "localsend_app.exe"
            exe.touch()
            file = Path(tmp) / 'nama spasi & unicode Ω.txt'
            file.write_text("test")
            command = localsend_command(exe, [file, file])
            self.assertEqual(command, [str(exe.resolve()), str(file.resolve())])
            with patch("core.subprocess.Popen") as launch:
                handoff(exe, [file])
                self.assertEqual(launch.call_args.args[0], command)
                self.assertFalse(launch.call_args.kwargs["shell"])
            with self.assertRaises(ValueError):
                localsend_command(exe, [Path(tmp) / "missing"])
            with self.assertRaises(ValueError):
                localsend_command(exe, [])


if __name__ == "__main__":
    unittest.main()
