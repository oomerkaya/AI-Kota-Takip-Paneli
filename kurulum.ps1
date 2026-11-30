# AI Kota Paneli kurulumu: sanal ortam, bagimliliklar ve masaustu kisayolu.
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $base

if (-not (Test-Path "$base\.venv\Scripts\python.exe")) {
    py -3.14 -m venv .venv
}
& "$base\.venv\Scripts\python.exe" -m pip install -q -r requirements.txt

$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut((Join-Path $desktop 'AI Kota Paneli.lnk'))
$lnk.TargetPath = "$env:WINDIR\System32\wscript.exe"
$lnk.Arguments = "`"$base\baslat.vbs`""
$lnk.WorkingDirectory = $base
$lnk.Description = 'Claude, Codex ve Antigravity kotalari'
$lnk.Save()
Write-Output "Kurulum tamam. Masaustundeki 'AI Kota Paneli' kisayolunu kullan."
