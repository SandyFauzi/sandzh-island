# Reproducible build: use Qt's matching VC runtime and Windows' own API sets.
from pathlib import Path
import PyQt6

root = Path(SPECPATH)
qt_bin = Path(PyQt6.__file__).parent / 'Qt6' / 'bin'
runtime = [p for p in qt_bin.glob('*.dll')
           if p.name.lower().startswith(('msvcp140', 'vcruntime140', 'concrt140', 'vccorlib140'))]
runtime_names = {p.name.lower() for p in runtime}
a = Analysis([str(root / 'app.py')], pathex=[str(root)],
             binaries=[], datas=[(str(root / 'MediaBridge.exe'), '.'), (str(root / 'app.ico'), '.')],
             hiddenimports=[], hookspath=[], hooksconfig={}, runtime_hooks=[],
             excludes=[], noarchive=False, optimize=0)
# Windows 10 resolves API-set contracts itself. Bundling copies found on PATH
# can shadow those contracts with obsolete exports (e.g. another tool's libheif).
a.binaries = [entry for entry in a.binaries
              if not Path(entry[0]).name.lower().startswith(('api-ms-win-', 'ext-ms-win-'))
              and Path(entry[0]).name.lower() not in ('ucrtbase.dll', 'icuuc.dll')
              and not Path(entry[0]).name.lower().startswith('icudt')
              and Path(entry[0]).name.lower() not in runtime_names]
a.binaries += [(p.name, str(p), 'BINARY') for p in runtime]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='SandzhIsland',
          debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
          console=False, disable_windowed_traceback=False, icon=str(root / 'app.ico'))
collection = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='SandzhIsland')
