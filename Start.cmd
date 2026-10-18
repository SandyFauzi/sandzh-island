@echo off
cd /d "%~dp0"
if exist "%~dp0SandzhIsland.exe" (
    start "" "%~dp0SandzhIsland.exe"
) else (
    where pythonw.exe >nul 2>&1
    if errorlevel 1 (
        echo Download the Windows package from https://github.com/SandyFauzi/sandzh-island/releases/latest
        echo Source builds require Python 3.12 and the dependencies in requirements.txt.
        pause
        exit /b 1
    )
    start "" pythonw.exe "%~dp0app.py"
)
