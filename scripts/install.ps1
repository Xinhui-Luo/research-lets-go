# Windows PowerShell wrapper for Research, Let's Go! cross-platform installer (`scripts/install.py`).
# Examples:
#   powershell -ExecutionPolicy Bypass -File scripts/install.ps1
#   powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target kimi --with-pdf-tools
#   powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --check-env

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InstallerPy = Join-Path $ScriptDir "install.py"

$PyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($PyLauncher) {
    & py -3 $InstallerPy @args
    exit $LASTEXITCODE
}

$PythonExe = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonExe) {
    $PythonExe = Get-Command python3 -ErrorAction SilentlyContinue
}
if (-not $PythonExe) {
    Write-Error "Python 3.9+ was not found in PATH. Install Python 3 from https://www.python.org/downloads/ (check 'Add python.exe to PATH') and retry."
    exit 1
}

& $PythonExe.Source $InstallerPy @args
exit $LASTEXITCODE
