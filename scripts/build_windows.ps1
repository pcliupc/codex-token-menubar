$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$PythonBin = if ($env:PYTHON_BIN) { $env:PYTHON_BIN } else { Join-Path $RootDir ".venv\Scripts\python.exe" }
$IconPath = Join-Path $RootDir "src\codex_token_menubar\assets\icons\app_icon.ico"
$BuildDir = Join-Path $RootDir "build\pyinstaller"
$DistDir = Join-Path $RootDir "dist"

if (-not (Test-Path $PythonBin)) {
    throw "Python runtime not found at $PythonBin"
}

& $PythonBin "$RootDir\scripts\generate_icons.py"
New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
New-Item -ItemType Directory -Force -Path $DistDir | Out-Null

& $PythonBin -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --name "CodexTokenUsage" `
    --icon "$IconPath" `
    --specpath "$BuildDir" `
    --workpath "$BuildDir\work" `
    --distpath "$DistDir" `
    --paths "$RootDir\src" `
    --add-data "$RootDir\src\codex_token_menubar\assets;codex_token_menubar/assets" `
    "$RootDir\src\codex_token_menubar\ui\tray.py"
