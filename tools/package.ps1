# Monta a pasta de distribuição em .dev\dist\tools (copie o CONTEÚDO dela para /roms/tools/ do console).
#   .dev\dist\tools\RetroHub.sh
#   .dev\dist\tools\RetroHub\        (app: main.py, retrohub/, vendor/, assets/)
#   .dev\dist\tools\RetroHub-Probe.sh (sondagem opcional)
$root = Split-Path $PSScriptRoot -Parent
$dist = Join-Path $root ".dev\dist\tools"
if (Test-Path $dist) { Remove-Item -Recurse -Force $dist }
New-Item -ItemType Directory -Force (Join-Path $dist "RetroHub") | Out-Null

robocopy (Join-Path $root "app") (Join-Path $dist "RetroHub") /E /XD __pycache__ /XF *.pyc /NFL /NDL /NJH /NJS | Out-Null

# scripts .sh precisam de fim de linha LF
foreach ($pair in @(@("launcher\RetroHub.sh", "RetroHub.sh"), @("tools\probe\RetroHub-Probe.sh", "RetroHub-Probe.sh"))) {
    $text = [IO.File]::ReadAllText((Join-Path $root $pair[0])) -replace "`r`n", "`n"
    [IO.File]::WriteAllText((Join-Path $dist $pair[1]), $text, (New-Object Text.UTF8Encoding $false))
}

$size = (Get-ChildItem $dist -Recurse -File | Measure-Object Length -Sum).Sum
"Pacote pronto: $dist ({0:N1} MB)" -f ($size / 1MB)
exit 0   # robocopy retorna 1 quando copiou arquivos; não é erro
