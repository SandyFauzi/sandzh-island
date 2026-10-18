$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    & "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /out:MediaBridge.exe /r:System.Web.Extensions.dll /r:System.Management.dll MediaBridge.cs
    if ($LASTEXITCODE -ne 0) { throw 'Media helper build failed' }
    python -m unittest -v test_core.py
    if ($LASTEXITCODE -ne 0) { throw 'Core tests failed' }
    python -m PyInstaller --noconfirm --clean --distpath .dist --workpath .build SandIsland.spec
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
    python collect_licenses.py '.dist\SandzhIsland'
    if ($LASTEXITCODE -ne 0) { throw 'Dependency notice collection failed' }
    Copy-Item -LiteralPath '.dist\SandzhIsland\SandzhIsland.exe' -Destination . -Force
    Copy-Item -LiteralPath '.dist\SandzhIsland\_internal' -Destination . -Recurse -Force
} finally {
    Pop-Location
}
