# Instalador em uma linha para Windows (PowerShell):
#   irm https://raw.githubusercontent.com/giovaniocan/linkedin-convites-diarios/main/instalar.ps1 | iex
# Baixa (ou atualiza) o projeto em %USERPROFILE%\linkedin-convites-diarios e roda o instalador.
# Para passar opcoes (ex.: --login), baixe e rode:  .\instalar.ps1 --login
$ErrorActionPreference = "Stop"
$Repo = "https://github.com/giovaniocan/linkedin-convites-diarios"
$Src = Join-Path $env:USERPROFILE "linkedin-convites-diarios"

$py = $null
foreach ($c in @("py", "python", "python3")) {
  $cmd = Get-Command $c -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source -notlike "*WindowsApps*") { $py = $c; break }
}
if (-not $py) {
  Write-Host "Instale o Python 3 primeiro (marque 'Add python.exe to PATH'): https://www.python.org/downloads/windows/"
  exit 1
}

if (Get-Command git -ErrorAction SilentlyContinue) {
  if (Test-Path (Join-Path $Src ".git")) { git -C $Src pull -q --ff-only }
  else { if (Test-Path $Src) { Remove-Item -Recurse -Force $Src }; git clone -q --depth 1 $Repo $Src }
} else {
  $tmp = Join-Path $env:TEMP ("lcd-" + [guid]::NewGuid())
  New-Item -ItemType Directory -Path $tmp | Out-Null
  Invoke-WebRequest "$Repo/archive/refs/heads/main.zip" -OutFile (Join-Path $tmp "r.zip")
  Expand-Archive (Join-Path $tmp "r.zip") -DestinationPath $tmp
  if (Test-Path $Src) { Remove-Item -Recurse -Force $Src }
  Move-Item (Join-Path $tmp "linkedin-convites-diarios-main") $Src
  Remove-Item -Recurse -Force $tmp
}

Set-Location (Join-Path $Src "scripts")
if ($py -eq "py") { & py -3 instalar.py @args } else { & $py instalar.py @args }
