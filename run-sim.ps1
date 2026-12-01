# Executa o RetroHub no simulador (Windows).
# Tudo (dados, cache, ROMs simuladas, bytecode) fica em .dev\ dentro do projeto.
#   Teclado: setas = direcional | Enter/Z = A | Esc/X/Backspace = B | C = X | V = Y
#            Q/E = L1/R1 | Espaco = START | Tab = SELECT | F3 = FPS/RAM
# Uso: .\run-sim.ps1            (janela 1024x768)
#      .\run-sim.ps1 -Scale 0.75
param([double]$Scale = 1.0)

$root = $PSScriptRoot
$dev = Join-Path $root ".dev"
$py = Join-Path $dev "venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Error "Ambiente .dev\venv nao encontrado."; exit 1 }

$env:RETROHUB_SIM = "1"
$env:RETROHUB_SCALE = "$Scale"
$env:PYTHONPYCACHEPREFIX = Join-Path $dev "pycache"
$env:TEMP = Join-Path $dev "tmp"
$env:TMP = $env:TEMP
& $py (Join-Path $root "app\main.py")
exit $LASTEXITCODE
