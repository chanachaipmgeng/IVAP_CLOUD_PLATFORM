# Generate IVAP one-pager PDF from HTML via Chrome or Edge headless.
# Usage: .\scripts\generate-one-pager-pdf.ps1

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$htmlPath = Join-Path $repoRoot "docs\one-pager\ivap-platform-one-pager.html"
$outPdf = Join-Path $repoRoot "docs\one-pager\IVAP-Platform-One-Pager.pdf"

if (-not (Test-Path $htmlPath)) {
    Write-Error "HTML not found: $htmlPath"
}

$fileUri = "file:///" + ($htmlPath -replace '\\', '/')
$browsers = @(
    "${env:ProgramFiles}\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "${env:ProgramFiles}\Microsoft\Edge\Application\msedge.exe"
)

$exe = $browsers | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $exe) {
    Write-Host "Chrome/Edge not found. Open manually and Print to PDF:"
    Write-Host "  $htmlPath"
    exit 1
}

if (Test-Path $outPdf) {
    try { Remove-Item -Force $outPdf }
    catch { $outPdf = Join-Path (Split-Path $outPdf) "IVAP-Platform-One-Pager-new.pdf" }
}

& $exe --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="$outPdf" $fileUri
Start-Sleep -Seconds 2

if (Test-Path $outPdf) {
    Write-Host "Created: $outPdf"
} else {
    Write-Error "PDF was not created. Try browser Print (Ctrl+P) on: $htmlPath"
}
