# Inicia o servico Fast Flights na porta 8001
Set-Location $PSScriptRoot
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --reload --port 8001
