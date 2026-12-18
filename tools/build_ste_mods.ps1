# ABOUTME: Monta o WotM_SteMods.exe (tools/ste_mods.py, chamado pelo godzilla_ste.bat) para o zip do release, com Python, Pillow e numpy dentro.
# ABOUTME: Usa o venv do kit de mods (tools/build_modkit.ps1, que roda antes e junta as licencas); saida em <runtime>\ste_mods_build\dist\.
#
# Uso: powershell -ExecutionPolicy Bypass -File tools\build_ste_mods.ps1 [-Runtime <pasta>]   (o tools\release.ps1 chama sozinho)
param([string]$Runtime = '')

$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
function Fail([string]$m) { Write-Host "ERRO: $m" -ForegroundColor Red; exit 1 }

if (-not $Runtime) {
    $saved = Join-Path $repo '.wotm_recomp_dir'
    $Runtime = if (Test-Path $saved) { (Get-Content $saved -TotalCount 1).Trim() } else { Join-Path (Split-Path $repo -Parent) 'wotm-recomp-win' }
}
$py = Join-Path $Runtime 'modkit_build\venv\Scripts\python.exe'
if (-not (Test-Path $py)) { Fail "falta $py (rode tools\build_modkit.ps1 antes)" }
$root = Join-Path $Runtime 'ste_mods_build'
$dist = Join-Path $root 'dist'
$work = Join-Path $root 'work'
Remove-Item -Recurse -Force $dist, $work -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $root | Out-Null

$tools = Join-Path $repo 'tools'
$data = @('--add-data', "$(Join-Path $tools 'ste\recipes');ste/recipes", '--add-data', "$(Join-Path $tools 'rigmaps\ste_*.json');rigmaps")
$hidden = 'modkit', 'monglb', 'ngpmesh', 'ngpanim', 'ngprig', 'ngpgraft', 'meshcheck', 'retarget', 'chr_moves', 'export_dae', 'eye_patch', 'eye_yellow', 'neck_blend', 'crowd', 'snd989', 'portrait',
          'ste_clips', 'ste_fx', 'ste_sound', 'ste_model' | ForEach-Object { '--hidden-import', $_ }
& $py -m PyInstaller --noconfirm --clean --onefile --console --name WotM_SteMods --icon (Join-Path $repo 'native\wotm.ico') @data `
    --paths $tools --paths (Join-Path $tools 'ste') @hidden --distpath $dist --workpath $work --specpath $work (Join-Path $tools 'ste_mods.py')
if ($LASTEXITCODE) { Fail 'PyInstaller falhou' }
$exe = Join-Path $dist 'WotM_SteMods.exe'
if (-not (Test-Path $exe)) { Fail "falta $exe" }
Write-Host ("WotM_SteMods.exe: {0:N1} MB  ({1})" -f ((Get-Item $exe).Length / 1MB), $exe)
