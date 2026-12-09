# Gera Conversor2023.exe (um arquivo só, sem instalação) com o PyInstaller.
# Uso:  powershell -ExecutionPolicy Bypass -File gerar_exe.ps1
# Cria um ambiente Python separado em .venv_build (não mexe no Python do sistema).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv_build\Scripts\python.exe")) {
    python -m venv .venv_build
}
$py = ".venv_build\Scripts\python.exe"
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet -r requirements.txt pyinstaller

$raiz = $PSScriptRoot
$tmp = Join-Path $env:TEMP "conversor2023_build"
& $py -m PyInstaller --noconfirm --clean --onefile --console `
    --name Conversor2023 `
    --add-data "$raiz/catalogo_2023.json;." `
    --add-data "$raiz/conhecidos_2024.json;." `
    --distpath "$raiz" --workpath "$tmp/work" --specpath "$tmp" `
    "$raiz/app.py"
if ($LASTEXITCODE -ne 0) { throw "O PyInstaller falhou." }
Write-Host "Pronto: $raiz\Conversor2023.exe"
