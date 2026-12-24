$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
& "$PSScriptRoot\.venv\Scripts\python.exe" -m PyInstaller --noconfirm --windowed --onedir --distpath .. --name EMAT-Designer --icon EMAT_icon.ico --exclude-module PySide6.QtWebEngineWidgets designer.py
if ($LASTEXITCODE) { throw 'Build failed' }
$target=Join-Path $PSScriptRoot '..\EMAT-Designer'
Copy-Item *.xlsx,*.npz,*.ico,*.md -Destination $target
Copy-Item licenses -Recurse -Destination $target
Copy-Item modes.png -Destination $target
