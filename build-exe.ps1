# Build a standalone Windows package of the app (no Python needed to run it)
#
# Windows (Windows PowerShell 5.1), from the project root with the venv set up:
#   powershell -ExecutionPolicy Bypass -File build-exe.ps1
#
# Requirements:
#   - venv with requirements-dev.txt installed (includes PyInstaller)
#
# Output:
#   dist/court-booker/      # the packaged app folder
#   dist/court-booker.zip   # the same folder, zipped to send to another computer

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
$app = "dist\court-booker"

Write-Host "Cleaning old artifacts..."
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

Write-Host "Building court-booker.exe..."
& $python -m PyInstaller main.py --name court-booker --onedir --noconfirm --clean `
    --distpath dist --workpath build --specpath build
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

Write-Host "Copying project files..."
Copy-Item run_booker.bat, install-task.ps1, config.json, .env.example $app

Write-Host "Creating court-booker.zip..."
# Freshly built files can be briefly locked (e.g. by antivirus scans), so retry
for ($attempt = 1; $attempt -le 5; $attempt++) {
    try {
        Compress-Archive -Path $app -DestinationPath dist\court-booker.zip -Force
        break
    } catch {
        if ($attempt -eq 5) { throw }
        Write-Host "Files still in use, retrying in 3 seconds..."
        Start-Sleep -Seconds 3
    }
}

Write-Host "Package built successfully: dist\court-booker.zip"
