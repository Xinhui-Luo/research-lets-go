# Windows PowerShell wrapper for Research, Let's Go! cross-platform installer (`scripts/install.py`).
# Examples:
#   powershell -ExecutionPolicy Bypass -File scripts/install.ps1
#   powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target kimi --with-pdf-tools
#   powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --check-env

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InstallerPy = Join-Path $ScriptDir "install.py"

function Test-RealPythonExe {
    param([string]$ExePath)
    if (-not $ExePath -or -not (Test-Path -LiteralPath $ExePath)) {
        return $false
    }
    # Skip Microsoft Store 0-byte WindowsApps stub (python.exe / python3.exe)
    if ($ExePath -match '(?i)\\Microsoft\\WindowsApps\\python3?\.exe$') {
        $item = Get-Item -LiteralPath $ExePath -ErrorAction SilentlyContinue
        if (-not $item -or $item.Length -eq 0) {
            return $false
        }
    }
    return $true
}

function Find-PythonCommand {
    param([string[]]$Names)
    foreach ($name in $Names) {
        $cmds = Get-Command $name -All -ErrorAction SilentlyContinue | Where-Object { $_.CommandType -eq 'Application' }
        foreach ($cmd in $cmds) {
            if (Test-RealPythonExe -ExePath $cmd.Source) {
                return $cmd.Source
            }
        }
    }
    return $null
}

# 1. Prefer an active virtualenv / Conda Python over the global `py -3` launcher
if ($env:VIRTUAL_ENV -and $env:VIRTUAL_ENV.Trim()) {
    $VenvPy = Join-Path $env:VIRTUAL_ENV "Scripts\python.exe"
    if (Test-RealPythonExe -ExePath $VenvPy) {
        & $VenvPy $InstallerPy @args
        exit $LASTEXITCODE
    }
}
if ($env:CONDA_PREFIX -and $env:CONDA_PREFIX.Trim()) {
    $CondaPy = Join-Path $env:CONDA_PREFIX "python.exe"
    if (Test-RealPythonExe -ExePath $CondaPy) {
        & $CondaPy $InstallerPy @args
        exit $LASTEXITCODE
    }
}
if (($env:VIRTUAL_ENV -and $env:VIRTUAL_ENV.Trim()) -or ($env:CONDA_PREFIX -and $env:CONDA_PREFIX.Trim())) {
    $EnvPython = Find-PythonCommand -Names @("python", "python3")
    if ($EnvPython) {
        & $EnvPython $InstallerPy @args
        exit $LASTEXITCODE
    }
}

# 2. Try Windows Python Launcher (`py -3`)
$PyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($PyLauncher) {
    & py -3 $InstallerPy @args
    exit $LASTEXITCODE
}

# 3. Fallback to real `python` / `python3` in PATH (skipping 0-byte WindowsApps stubs)
$PythonExe = Find-PythonCommand -Names @("python", "python3")
if (-not $PythonExe) {
    Write-Error "Python 3.9+ was not found in PATH. Install Python 3 from https://www.python.org/downloads/ (check 'Add python.exe to PATH') and retry."
    exit 1
}

& $PythonExe $InstallerPy @args
exit $LASTEXITCODE
