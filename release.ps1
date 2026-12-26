param([string]$IsccPath = '')
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not $IsccPath) {
        $taskIscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
        if ($taskIscc) { $IsccPath = $taskIscc.Source }
        else {
            foreach ($taskCandidate in @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 7\ISCC.exe")) {
                if (Test-Path -LiteralPath $taskCandidate) { $IsccPath = $taskCandidate; break }
            }
        }
    }
    if (-not (Test-Path -LiteralPath $IsccPath -PathType Leaf)) { throw 'Install Inno Setup 6.7+ or pass -IsccPath.' }
    & '.\build.ps1'
    $taskVersion = (Get-Content -LiteralPath VERSION -Raw).Trim()
    if ($taskVersion -notmatch '^\d+\.\d+\.\d+$') { throw 'VERSION must contain major.minor.patch.' }
    $taskPackage = (Resolve-Path -LiteralPath '.dist\SandzhIsland').Path
    $taskRelease = Join-Path $PSScriptRoot '.release'
    New-Item -ItemType Directory -Path $taskRelease -Force | Out-Null
    Compress-Archive -LiteralPath $taskPackage -DestinationPath (Join-Path $taskRelease "Sandzh-Island-$taskVersion-windows-x64-portable.zip") -Force
    & $IsccPath "/DAppVersion=$taskVersion" "/DPackageDir=$taskPackage" "/DReleaseDir=$taskRelease" 'installer.iss'
    if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed' }
    $taskChecksums = Get-ChildItem -LiteralPath $taskRelease -File | Where-Object { $_.Name -in "Sandzh-Island-$taskVersion-windows-x64-setup.exe", "Sandzh-Island-$taskVersion-windows-x64-portable.zip" } | Sort-Object Name | ForEach-Object {
        $taskHash = Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256
        $taskHash.Hash.ToLowerInvariant() + '  ' + $_.Name
    }
    $taskChecksums | Set-Content -LiteralPath (Join-Path $taskRelease 'SHA256SUMS.txt') -Encoding ascii
    Get-ChildItem -LiteralPath $taskRelease -File | Select-Object Name,Length
} finally {
    Pop-Location
}
