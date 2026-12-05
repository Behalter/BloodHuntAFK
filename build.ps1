<#
Builds the release: dist\BloodHuntAFK\ (the exes, settings.py, the README, the profiles) and
dist\BloodHuntAFK-<version>.zip. Run it from this folder:

    powershell -ExecutionPolicy Bypass -File build.ps1              (version from git: the tag, or the commit)
    powershell -ExecutionPolicy Bypass -File build.ps1 -Version v1.0
    powershell -ExecutionPolicy Bypass -File build.ps1 -NoAdmin     (test build: the exes don't ask for admin)

It installs the requirements and PyInstaller into .venv (made if missing). Only these go in the zip:
settings.py, README.md, each profile's profile.json and templates\ (NAME.png + NAME.json),
the 16x9 wave_templates.npz and chrono_templates.npz recognition bundles, and the optional 16x9 arcana_templates.npz
(reference digits for the observation-only Arcana observer) when the file exists.
Never shots\, routines\, debug\ or bot.log: those show your in-game UID.
GitHub Actions runs this same script for releases (.github\workflows\release.yml).
#>
param([string]$Version = "", [switch]$NoAdmin)

Set-Location $PSScriptRoot
$waveBundle = "profiles\16x9\wave_templates.npz"
if (-not (Test-Path $waveBundle -PathType Leaf)) { throw "Missing required wave recognition bundle: $waveBundle" }
$chronoBundle = "profiles\16x9\chrono_templates.npz"
if (-not (Test-Path $chronoBundle -PathType Leaf)) { throw "Missing required Chrono Rush recognition bundle: $chronoBundle" }
$arcanaBundle = "profiles\16x9\arcana_templates.npz"      # optional: only the Arcana observer reads it
$lobbySmeltBundle = "profiles\16x9\lobby_smelt_templates.npz"   # optional: only the experimental lobby smelting reads it
$cardsBundle = "profiles\16x9\arcana_cards.npz"           # optional: only the Arcana buyer reads it
$orderFile = "data\arcana\thor_preference_order.json"  # optional: the owner-approved Thor order
$py = ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    python -m venv .venv
    if ($LASTEXITCODE) { throw "Couldn't make .venv (is Python installed?)" }
}
& $py -m pip install --disable-pip-version-check -q -r requirements.txt -r requirements-build.txt
if ($LASTEXITCODE) { throw "pip install failed" }

if (-not $Version) {
    $Version = git describe --tags --always --dirty 2>$null
    if ($LASTEXITCODE -or -not $Version) { $Version = "dev" }
}
$env:BLOODHUNT_NO_ADMIN = if ($NoAdmin) { "1" } else { "0" }

& $py -m PyInstaller --noconfirm --clean --log-level WARN BloodHuntAFK.spec
if ($LASTEXITCODE) { throw "PyInstaller failed" }

$out = "dist\BloodHuntAFK"
Copy-Item bloodhunt\settings.py "$out\settings.py" -ErrorAction Stop
Copy-Item README.md $out -ErrorAction Stop
foreach ($p in Get-ChildItem profiles -Directory) {
    if (-not (Test-Path "$($p.FullName)\profile.json")) { continue }
    $dst = "$out\profiles\$($p.Name)"
    New-Item -ItemType Directory -Force "$dst\templates" | Out-Null
    Copy-Item "$($p.FullName)\profile.json" $dst -ErrorAction Stop
    Get-ChildItem "$($p.FullName)\templates" -File -Include *.png, *.json -Recurse |
        Copy-Item -Destination "$dst\templates" -ErrorAction Stop
}

# The runtime loads this from the release folder, not from PyInstaller's internal data.
Copy-Item $waveBundle "$out\profiles\16x9\wave_templates.npz" -ErrorAction Stop
if ((Get-FileHash $waveBundle -Algorithm SHA256).Hash -ne (Get-FileHash "$out\profiles\16x9\wave_templates.npz" -Algorithm SHA256).Hash) {
    throw "Packaged wave recognition bundle differs from the source"
}

Copy-Item $chronoBundle "$out\profiles\16x9\chrono_templates.npz" -ErrorAction Stop
if ((Get-FileHash $chronoBundle -Algorithm SHA256).Hash -ne (Get-FileHash "$out\profiles\16x9\chrono_templates.npz" -Algorithm SHA256).Hash) {
    throw "Packaged Chrono Rush recognition bundle differs from the source"
}

if (Test-Path $arcanaBundle -PathType Leaf) {
    Copy-Item $arcanaBundle "$out\profiles\16x9\arcana_templates.npz" -ErrorAction Stop
    if ((Get-FileHash $arcanaBundle -Algorithm SHA256).Hash -ne (Get-FileHash "$out\profiles\16x9\arcana_templates.npz" -Algorithm SHA256).Hash) {
        throw "Packaged Arcana reference digits differ from the source"
    }
}

if (Test-Path $lobbySmeltBundle -PathType Leaf) {
    Copy-Item $lobbySmeltBundle "$out\profiles\16x9\lobby_smelt_templates.npz" -ErrorAction Stop
    if ((Get-FileHash $lobbySmeltBundle -Algorithm SHA256).Hash -ne (Get-FileHash "$out\profiles\16x9\lobby_smelt_templates.npz" -Algorithm SHA256).Hash) {
        throw "Packaged lobby smelting screen images differ from the source"
    }
}

foreach ($pair in @(@($cardsBundle, "$out\profiles\16x9\arcana_cards.npz"), @($orderFile, "$out\data\arcana\thor_preference_order.json"))) {
    if (Test-Path $pair[0] -PathType Leaf) {
        New-Item -ItemType Directory -Force (Split-Path $pair[1]) | Out-Null
        Copy-Item $pair[0] $pair[1] -ErrorAction Stop
        if ((Get-FileHash $pair[0] -Algorithm SHA256).Hash -ne (Get-FileHash $pair[1] -Algorithm SHA256).Hash) {
            throw "Packaged Arcana buyer file differs from the source: $($pair[0])"
        }
    }
}

$zip = "dist\BloodHuntAFK-$Version.zip"
# Antivirus often scans the new files right after PyInstaller writes them, which locks them for a moment.
for ($try = 1; ; $try++) {
    if (Test-Path $zip) { Remove-Item $zip -ErrorAction Stop }
    try {
        Compress-Archive -Path $out -DestinationPath $zip -ErrorAction Stop
        break
    } catch {
        if ($try -ge 10) { throw }
        Write-Host "A file is still in use (antivirus scan?) - trying again in 3 s"
        Start-Sleep -Seconds 3
    }
}
Write-Host "Built $out and $zip"
