# Cria o ambiente virtual e instala as dependencias do servico de hoteis
Set-Location $PSScriptRoot
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Write-Host "`nPronto. Para iniciar: .\iniciar-hoteis.ps1" -ForegroundColor Cyan
