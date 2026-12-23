$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
python -m PyInstaller --noconfirm --windowed --onedir --distpath v2.6 --name EMAT-Designer --icon EMAT_icon.ico --exclude-module PySide6.QtWebEngineWidgets designer.py
if ($LASTEXITCODE) { throw 'Build failed' }
Copy-Item *.xlsx,*.npz,*.ico,*.md -Destination v2.6\EMAT-Designer

Copy-Item licenses -Recurse -Destination v2.6\EMAT-Designer

Copy-Item modes.png -Destination v2.6\EMAT-Designer
