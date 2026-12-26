# Sandzh Island

A live island at the top edge of Windows, by **SandyFauzi**. It changes its shape with what happens: a new song, the volume, the charger, a running timer, a finished conversion. Opened, it has system readings, media controls, a focus timer, reminders, file conversion, and file handoff to LocalSend.

[Download Windows installer](https://github.com/SandyFauzi/sandzh-island/releases/latest) · [Portable download](https://github.com/SandyFauzi/sandzh-island/releases/latest) · [Report an issue](https://github.com/SandyFauzi/sandzh-island/issues)

![The closed island: a new song, music, two activities parting, two activities, charging, timer over](docs/live-v2.png)

![The open island, page Overview](docs/overview-v2.png)

## Install

**Windows 10 22H2 or Windows 11, x64.** Python is not needed for the downloads.

1. Open [Releases](https://github.com/SandyFauzi/sandzh-island/releases/latest).
2. Download the latest `windows-x64-setup.exe` asset and run it.
3. Launch **Sandzh Island** from Start. Hover over the small white line at the top of your screen.

The installer installs for your Windows account without administrator access. A desktop shortcut is optional; automatic startup is off until you enable it in settings. Uninstall through Windows Settings → Apps. Saved tasks/settings are kept so you can reinstall.

**Portable:** download the ZIP, extract the entire `SandzhIsland` folder, then open `SandzhIsland.exe`. Keep `_internal` and the executable together. Portable here means no installer is required; settings still use the Windows user profile.

The Windows installer is unsigned, so Windows may show an unknown-publisher/SmartScreen prompt. SHA-256 checksums are included with the release. The installer does not bundle fonts, LocalSend, or sensor drivers.

## Use

- Hover to expand; move away to collapse. Click the header to pin.
- **Ctrl+Alt+Space:** show and expand. **Ctrl+Alt+D:** hide/show. **Esc:** unpin and collapse.
- Open the menu with the three-dot button, a right-click, or the tray icon. It has the screen, the distance to the edge, glass, hiding in full screen, and start with Windows.
- The white line at the edge gives way when something happens. With **Collapse to a Line** off, date and time stay visible instead.
- **Show Live Activities** off: only alerts and running conversions appear by themselves.

## Live activities

| Event | What you see |
| --- | --- |
| New song | Cover, title and artist, then only the cover and bars that follow the real loudness |
| Focus timer | Ring and countdown; when it ends, buttons to start again or close |
| Conversion | Progress; when it ends, a button that shows the files |
| Volume, charger | A bar, or the battery filling up |
| Copied text | A short note, if **Show Copied Text** is on |

Two lasting activities share the place: the second one parts from the pill as a bubble. Click either one to open its page. Motion uses springs and respects the Windows animation setting. The interface uses SF Pro when it is installed, otherwise Segoe UI.

## Pages

| Page | Features |
| --- | --- |
| Overview | CPU, GPU, RAM and VRAM, network, battery, date and time, folder shortcuts |
| Media | Track, artist, artwork and timeline when the player supplies them, media keys, volume |
| Focus | Timer from 5 to 60 minutes |
| Send | Drop or choose files, then continue in LocalSend |
| Convert | Drop files and choose a format. Needs Sandzh Convert, otherwise the page is hidden |
| Tasks | Add, tick, edit and remove reminders; saved locally |

The first folder shortcut opens `S:\Code` when it exists, otherwise Documents. Downloads shows temporary browser download files, without inventing progress percentages.

## LocalSend

Install [LocalSend](https://localsend.org/) separately. Drop files/folders onto Sandzh Island, choose **Send**, then the button **Send**, and choose the receiving device there. If it is not found automatically, choose its location in the menu. The integration was tested with LocalSend 1.17.0.

LocalSend manages discovery, recipients, approval, and transfer progress. Sandzh Island never chooses a recipient automatically and does not implement its own network transfer service.

## Hardware and availability

- GPU readings currently require an NVIDIA driver exposing NVML. AMD/Intel GPU readings are not implemented; missing values show a dash.
- CPU clock is Windows-reported frequency, not the effective clock per core.
- CPU temperature needs a running LibreHardwareMonitor/OpenHardwareMonitor provider exposing it. Sensor access permissions depend on that separate app. Sandzh Island does not install a driver; restart it after starting the provider.
- Media metadata depends on the player exposing a Windows media session. Transport buttons use Windows media keys.
- Glass appearance depends on the Windows compositor. It can be disabled.

GPU sampling stops and releases NVML when Overview is not visible. CPU/RAM/network sampling also runs only while Overview is visible. Media updates use an event-driven .NET Framework helper; no permanent PowerShell process runs, and nothing moves without a reason: the bars read the loudness of Windows only while music plays and somebody can see them. No fixed CPU/memory usage is guaranteed across machines.

## Local data

Settings and tasks: `%LOCALAPPDATA%\SandIsland\settings.json`. Errors: `%LOCALAPPDATA%\SandIsland\error.log`. The legacy folder name preserves earlier versions' data. The selected file queue and optional clipboard preview stay in memory. Clipboard preview is off by default and keeps no history.

Artwork is read from the active Windows media session and kept in memory. Sandzh Island has no telemetry, cloud account, or automatic updates. Source and packages exclude personal settings, credentials, user documents, and fonts.

## Build from source

Use Windows x64 with Python **3.12.5** and the installed .NET Framework compiler. No .NET SDK is required.

```powershell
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
python smoke_test.py ..\preview            # or one group: shapes, pages, files
.\.dist\SandzhIsland\SandzhIsland.exe --self-check C:\Temp\SandzhIsland-check
```

The smoke check uses temporary settings and mocks LocalSend launch. The packaged check opens real windows, writes screenshots and diagnostics, and exits. Validation includes Windows 10 22H2, two 1920×1080 monitors, SF Pro Display, NVIDIA NVML, all pages, and the live activities.

## License and credits

Copyright © 2026 **SandyFauzi**. Sandzh Island is **GPL-3.0-only**; see [LICENSE](LICENSE), [NOTICE](NOTICE), and [third-party notices/source links](THIRD_PARTY_NOTICES.md). It uses PyQt6, Qt, psutil, Python, and Windows APIs. Font files and LocalSend are not bundled.

Independently authored, with behavior inspiration from [rajsriv's Dynamic Island](https://github.com/rajsriv/dynamic-island-for-windows/releases) and the [Windhawk mod](https://windhawk.net/mods/dynamic-island-for-windows). Their code/assets were not copied. This project is not affiliated with those projects or Apple.
