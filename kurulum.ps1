# AI Kota Paneli kurulumu: sanal ortam, bagimliliklar, masaustu kisayolu ve acilista otomatik baslatma.
#   powershell -ExecutionPolicy Bypass -File kurulum.ps1                       -> kurar, acilista baslatmayi acar
#   powershell -ExecutionPolicy Bypass -File kurulum.ps1 -OtomatikBaslatmaYok  -> acilista baslatmayi kapatir
param([switch]$OtomatikBaslatmaYok)
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $base

if (-not (Test-Path "$base\.venv\Scripts\python.exe")) {
    py -3.14 -m venv .venv
}
& "$base\.venv\Scripts\python.exe" -m pip install -q -r requirements.txt

$shell = New-Object -ComObject WScript.Shell
function New-PanelShortcut([string]$path, [string]$extraArgs) {
    $lnk = $shell.CreateShortcut($path)
    $lnk.TargetPath = "$env:WINDIR\System32\wscript.exe"
    $lnk.Arguments = ("`"$base\baslat.vbs`" " + $extraArgs).Trim()
    $lnk.WorkingDirectory = $base
    $lnk.Description = 'Claude, Codex ve Antigravity kotalari'
    $lnk.Save()
}

New-PanelShortcut (Join-Path ([Environment]::GetFolderPath('Desktop')) 'AI Kota Paneli.lnk') ''

# Baslangic klasoru yalniz bu kullanicinin oturumu icindir; yonetici izni gerekmez.
$startupLnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'AI Kota Paneli.lnk'
if ($OtomatikBaslatmaYok) {
    if (Test-Path $startupLnk) { Remove-Item $startupLnk -Force }
    Write-Output "Acilista otomatik baslatma kapatildi."
} else {
    New-PanelShortcut $startupLnk '/sessiz'
    Write-Output "Acilista otomatik baslatma acik (tarayici acilmaz, panel arka planda calisir)."
}
Write-Output "Kurulum tamam. Paneli gormek icin masaustundeki 'AI Kota Paneli' kisayolunu kullan."
