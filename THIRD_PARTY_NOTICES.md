# Third-party notices and corresponding source

Sandzh Island's own source is GPL-3.0-only. Source for each release, including all application build/installer scripts, is available from that release's **Source code** links and the matching tag in [SandyFauzi/sandzh-island](https://github.com/SandyFauzi/sandzh-island).

Binary packages include the installed dependency license texts in `licenses/` and exact versions in `licenses/versions.json`. The pinned build environment is `requirements-build.txt`. Upstream components are unmodified.

| Component | License | Corresponding upstream source |
| --- | --- | --- |
| Python 3.12.5 | PSF and included notices | [Python 3.12.5 source](https://www.python.org/ftp/python/3.12.5/Python-3.12.5.tar.xz) |
| PyQt6 6.11.0 | GPLv3 | [PyQt6 6.11.0 source distribution](https://pypi.org/project/PyQt6/6.11.0/#files) |
| Qt 6.11.1 runtime, packaged as PyQt6-Qt6 | LGPLv3/GPL and upstream third-party notices | [Qt 6.11.1 source archives](https://download.qt.io/archive/qt/6.11/6.11.1/submodules/) |
| PyQt6-sip 13.11.1 | BSD 2-Clause | [PyQt6-sip 13.11.1 source distribution](https://pypi.org/project/PyQt6-sip/13.11.1/#files) |
| psutil 6.0.0 | BSD 3-Clause | [psutil 6.0.0 source distribution](https://pypi.org/project/psutil/6.0.0/#files) |
| PyInstaller 6.11.1 bootloader/runtime | GPLv2+ with bootloader distribution exception | [PyInstaller 6.11.1 source](https://github.com/pyinstaller/pyinstaller/tree/v6.11.1) |

The Qt archives above provide source for the runtime modules, plugins, and their bundled third-party components. Relevant modules include qtbase, qtsvg, qtimageformats, and the Qt PDF component in qtwebengine. The app does not modify or prevent replacement of the bundled runtime DLLs. Windows builds use the matching Visual C++ runtime supplied with the Qt wheel; Microsoft retains its applicable redistribution terms.

The installer is built with [Inno Setup](https://jrsoftware.org/), which has its own [license](https://github.com/jrsoftware/issrc/blob/main/license.txt). The Inno Setup compiler is not part of the application download.

**Fonts:** Garet belongs to Type Forward and is optional. No Garet or Segoe UI font files are bundled. Install Garet separately from [Type Forward](https://typeforward.com/typefaces/garet/) if desired; otherwise the app uses Windows' installed Segoe UI.

**LocalSend:** not bundled or modified. The user installs it separately; Sandzh Island passes selected local paths to its executable. Transfer discovery, approval, recipients, and progress remain in LocalSend.
