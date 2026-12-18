# Cria o ambiente virtual e instala as dependencias do servico de voos
Set-Location $PSScriptRoot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install "fast-flights>=3,<4" fastapi uvicorn
Write-Host "`nPronto. Para iniciar: .\iniciar-voos.ps1" -ForegroundColor Cyan
