<#
.SYNOPSIS
  Inicia o protótipo Next Destinos em http://localhost:8003

.DESCRIPTION
  - Verifica se os serviços de voos (8001) e hotéis (8002) estão respondendo e informa o resultado.
  - Cria o ambiente virtual (.venv) e instala as dependências na primeira execução.
  - Inicia o backend FastAPI (que também serve o frontend) na porta 8003.
  - NÃO encerra processos externos nem altera outras aplicações.

.PARAMETER Whatsapp
  Número oficial da agência, somente dígitos com DDI e DDD (ex.: 5581999999999).
  Sem ele, o protótipo oferece apenas o botão "Copiar cotação".

.PARAMETER Demo
  Força o modo demonstração (dados locais previamente consultados).

.PARAMETER Abrir
  Abre o navegador ao iniciar.

.EXAMPLE
  .\iniciar.ps1
  .\iniciar.ps1 -Whatsapp 5581999999999 -Abrir
  .\iniciar.ps1 -Demo
#>
param(
    [string]$Whatsapp = "",
    [switch]$Demo,
    [switch]$Abrir
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$PortaBackend = 8003

function Test-Porta([int]$Porta) {
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $ar = $cliente.BeginConnect("127.0.0.1", $Porta, $null, $null)
        if ($ar.AsyncWaitHandle.WaitOne(1500) -and $cliente.Connected) { $cliente.EndConnect($ar); return $true }
        return $false
    } catch { return $false } finally { $cliente.Close() }
}

Write-Host ""
Write-Host "=== Next Destinos - protótipo ===" -ForegroundColor Cyan

# 1) Serviços externos (somente verificação)
$voos   = Test-Porta 8001
$hoteis = Test-Porta 8002
if ($voos)   { Write-Host "[OK]  Serviço de voos (Fast Flights) respondendo na porta 8001" -ForegroundColor Green }
else         { Write-Host "[!!]  Serviço de voos NÃO está respondendo na porta 8001" -ForegroundColor Yellow
               Write-Host "      Inicie com: cd teste-fast-flights; .\iniciar-voos.ps1" }
if ($hoteis) { Write-Host "[OK]  Serviço de hotéis (Google Hotels Scraper) respondendo na porta 8002" -ForegroundColor Green }
else         { Write-Host "[!!]  Serviço de hotéis NÃO está respondendo na porta 8002" -ForegroundColor Yellow
               Write-Host "      Inicie com: cd hotel-api; .\iniciar-hoteis.ps1" }
if (-not ($voos -and $hoteis) -and -not $Demo) {
    Write-Host "      O protótipo abrirá mesmo assim; você pode usar o MODO DEMONSTRAÇÃO na página." -ForegroundColor Yellow
}

# 2) Porta do backend livre?
if (Test-Porta $PortaBackend) {
    Write-Host "[ERRO] A porta $PortaBackend já está em uso por outro processo. Nada foi encerrado." -ForegroundColor Red
    Write-Host "       Feche a aplicação que a usa (ou o protótipo já iniciado) e tente novamente."
    exit 1
}

# 3) Ambiente virtual e dependências
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "Criando ambiente virtual (.venv)..." -ForegroundColor Cyan
    if (Get-Command python -ErrorAction SilentlyContinue) { python -m venv .venv }
    elseif (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m venv .venv }
    else { Write-Host "[ERRO] Python 3 não encontrado. Instale o Python 3.10+ e marque 'Add to PATH'." -ForegroundColor Red; exit 1 }
    Write-Host "Instalando dependências..." -ForegroundColor Cyan
    & $python -m pip install --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE -ne 0) { Write-Host "[ERRO] Falha ao instalar as dependências." -ForegroundColor Red; exit 1 }
}

# 4) Configuração por variáveis de ambiente (somente neste processo)
if ($Whatsapp) { $env:WHATSAPP_NUMBER = $Whatsapp }
if ($Demo)     { $env:NEXT_DEMO = "1" }
if ($env:WHATSAPP_NUMBER) { Write-Host "WhatsApp da agência configurado." } else { Write-Host "WhatsApp da agência NÃO configurado (somente 'Copiar cotação')." -ForegroundColor Yellow }
if ($env:NEXT_DEMO -eq "1") { Write-Host "MODO DEMONSTRAÇÃO forçado." -ForegroundColor Yellow }

# 5) Backend
Write-Host ""
Write-Host "Acesse: http://localhost:$PortaBackend" -ForegroundColor Green
Write-Host "Ctrl+C encerra apenas o protótipo." -ForegroundColor DarkGray
Write-Host ""
if ($Abrir) { Start-Process "http://localhost:$PortaBackend" }
& $python -m uvicorn backend.main:app --host 127.0.0.1 --port $PortaBackend
