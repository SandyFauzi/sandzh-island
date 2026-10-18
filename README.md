# Sandzh Island

A small floating activity capsule for Windows, by **SandyFauzi**. Dark glass, smooth transitions, useful system readings, media controls, a focus timer, tasks, and file handoff to LocalSend.

[Download Windows installer](https://github.com/SandyFauzi/sandzh-island/releases/latest) · [Portable download](https://github.com/SandyFauzi/sandzh-island/releases/latest) · [Report an issue](https://github.com/SandyFauzi/sandzh-island/issues)

![Sandzh Island Overview](docs/overview.png)

## Install

**Windows 10 22H2 or Windows 11, x64.** Python is not needed for the downloads.

1. Open [Releases](https://github.com/SandyFauzi/sandzh-island/releases/latest).
2. Download `Sandzh-Island-0.1.0-windows-x64-setup.exe` and run it.
3. Launch **Sandzh Island** from Start. Hover over the small white line at the top of your screen.

The installer installs for your Windows account without administrator access. A desktop shortcut is optional; automatic startup is off until you enable it in settings. Uninstall through Windows Settings → Apps. Saved tasks/settings are kept so you can reinstall.

**Portable:** download the ZIP, extract the entire `SandzhIsland` folder, then open `SandzhIsland.exe`. Keep `_internal` and the executable together. Portable here means no installer is required; settings still use the Windows user profile.

This first release is unsigned, so Windows may show an unknown-publisher/SmartScreen prompt. SHA-256 checksums are included with the release. The installer does not bundle fonts, LocalSend, or sensor drivers.

## Use

- Hover to expand; move away to collapse. Click the header to pin.
- **Ctrl+Alt+Space:** show and expand. **Ctrl+Alt+D:** hide/show. **Esc:** unpin and collapse.
- Open **Settings** with the three-dot button, right-click, or the tray icon.
- Choose your monitor, top offset, glass effect, fullscreen hiding, and optional startup.
- **Settings → Edge bar color:** choose a preset or **Custom…**. The concealed line defaults to white.
- Disable **Collapse to a top edge line** if you prefer a compact capsule while idle.

The active tab is a full colored pill. Animations run only when something changes and respect Windows' animation setting. Garet Book/Heavy is used when installed; otherwise the interface uses Segoe UI. Garet can be obtained separately from [Type Forward](https://typeforward.com/typefaces/garet/).

## Activities

| Tab | Features |
| --- | --- |
| Overview | CPU/RAM usage, NVIDIA GPU usage/VRAM/temperature/clock, CPU clock, battery, network, local time/date, shortcuts |
| Media | Active Windows media-session metadata, previous/play-pause/next, system volume |
| Focus | Adjustable focus timer, pause/resume/reset, completion sound and notification |
| Send | Drag/drop or choose local files/folders, then continue in LocalSend |
| Tasks | Add, complete, double-click to edit, delete; saved locally |

The first folder shortcut opens `S:\Code` when it exists, otherwise Documents. Downloads shows temporary browser download files, without inventing progress percentages.

![Focus timer](docs/focus.png)

## LocalSend

Install [LocalSend](https://localsend.org/) separately. Drop files/folders onto Sandzh Island, then select **Continue in LocalSend** and choose the receiving device there. If it is not found automatically, use **Settings → Choose LocalSend location…**. The integration was tested with LocalSend 1.17.0.

LocalSend manages discovery, recipients, approval, and transfer progress. Sandzh Island never chooses a recipient automatically and does not implement its own network transfer service.

## Hardware and availability

- GPU readings currently require an NVIDIA driver exposing NVML. AMD/Intel GPU readings are not implemented; missing values show a dash.
- CPU clock is Windows-reported frequency, not the effective clock per core.
- CPU temperature needs a running LibreHardwareMonitor/OpenHardwareMonitor provider exposing it. Sensor access permissions depend on that separate app. Sandzh Island does not install a driver; restart it after starting the provider.
- Media metadata depends on the player exposing a Windows media session. Transport buttons use Windows media keys.
- Glass appearance depends on the Windows compositor. It can be disabled.

GPU sampling stops and releases NVML when Overview is not visible. CPU/RAM/network sampling also runs only while Overview is visible. Media updates use an event-driven .NET Framework helper; no permanent PowerShell process or ambient animation loop runs. No fixed CPU/memory usage is guaranteed across machines.

## Local data

Settings and tasks: `%LOCALAPPDATA%\SandIsland\settings.json`. Errors: `%LOCALAPPDATA%\SandIsland\error.log`. The legacy folder name preserves earlier versions' data. The selected file queue and optional clipboard preview stay in memory. Clipboard preview is off by default and keeps no history.

No telemetry, cloud account, automatic update service, or app internet requests are implemented. Source and packages do not contain personal settings, credentials, user documents, or Garet font files.

## Build from source

Use Windows x64 with Python **3.12.5** and the installed .NET Framework compiler. No .NET SDK is required.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-build.txt
.\build.ps1
```

The folder package is `.dist\SandzhIsland`. `build.ps1` compiles `MediaBridge.cs`, runs the core checks, builds the executable, and collects dependency licenses. It uses a folder package to avoid extraction/DLL collisions at startup.

To build the installer and portable ZIP, install [Inno Setup 6.7+](https://jrsoftware.org/isdl.php), then run:

```powershell
.\release.ps1
# Or: .\release.ps1 -IsccPath 'C:\path\to\ISCC.exe'
```

Packages and `SHA256SUMS.txt` are written to `.release`. The Windows CI workflow builds a portable artifact on pushes/PRs; public downloads are attached to GitHub Releases.

Checks:

```powershell
python -m unittest -v test_core.py
python smoke_test.py ..\preview
.\.dist\SandzhIsland\SandzhIsland.exe --self-check C:\Temp\SandzhIsland-check --capture-all
```

The smoke check uses temporary settings and mocks LocalSend launch; it does not transmit files. The packaged check opens real windows, writes screenshots/diagnostics, and exits. Hardware availability depends on the machine. Validation so far includes Windows 10 22H2, two 1920×1080 monitors, Garet, NVIDIA NVML, media/volume, all activities, and concealment. Windows 11 and other display configurations still need community testing.

## License and credits

Copyright © 2026 **SandyFauzi**. Sandzh Island is **GPL-3.0-only**; see [LICENSE](LICENSE), [NOTICE](NOTICE), and [third-party notices/source links](THIRD_PARTY_NOTICES.md). It uses PyQt6, Qt, psutil, Python, and Windows APIs. Font files and LocalSend are not bundled.

Independently authored, with behavior inspiration from [rajsriv's Dynamic Island](https://github.com/rajsriv/dynamic-island-for-windows/releases) and the [Windhawk mod](https://windhawk.net/mods/dynamic-island-for-windows). Their code/assets were not copied. This project is not affiliated with those projects or Apple.
