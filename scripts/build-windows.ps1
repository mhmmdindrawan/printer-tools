# Builds dist\PrinterTools.exe, which runs without Python installed.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
if (-not (Test-Path .venv)) { py -3 -m venv .venv }
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt pyinstaller
if ($LASTEXITCODE) { exit $LASTEXITCODE }
.venv\Scripts\python.exe -m PyInstaller --noconfirm --log-level WARN --onefile --windowed --name PrinterTools printer_tools\__main__.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Get-Item dist\PrinterTools.exe
