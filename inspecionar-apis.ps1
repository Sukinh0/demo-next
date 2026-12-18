# Salva as respostas REAIS das APIs locais na pasta analise\  (usado para confirmar estruturas JSON)
# Uso: .\inspecionar-apis.ps1   (os servicos 8001 e 8002 devem estar rodando)
$ErrorActionPreference = "Continue"
$out = Join-Path $PSScriptRoot "analise"
New-Item -ItemType Directory -Force -Path $out | Out-Null

function Salvar($nome, $url) {
    Write-Host "GET $url"
    try {
        $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 120
        # grava os bytes originais (UTF-8) sem reinterpretar a codificacao
        [System.IO.File]::WriteAllBytes((Join-Path $out "$nome.json"), $r.RawContentStream.ToArray())
        Write-Host "  OK -> analise\$nome.json" -ForegroundColor Green
        return [System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray())
    } catch {
        $corpo = ""
        try { $sr = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream()); $corpo = $sr.ReadToEnd() } catch {}
        Write-Host "  FALHOU: $($_.Exception.Message)" -ForegroundColor Red
        if ($corpo) { Write-Host "  Corpo da resposta: $corpo" -ForegroundColor DarkYellow }
        "ERRO: $($_.Exception.Message)`n$corpo" | Out-File -Encoding utf8 (Join-Path $out "$nome.erro.txt")
        return $null
    }
}

Salvar "voos_GRU_REC" "http://localhost:8001/flights?origin=GRU&destination=REC&date=2027-02-10&adults=1&currency=BRL" | Out-Null
Salvar "voos_REC_GRU" "http://localhost:8001/flights?origin=REC&destination=GRU&date=2027-02-17&adults=1&currency=BRL" | Out-Null
Salvar "voos_GRU_REC_2adultos" "http://localhost:8001/flights?origin=GRU&destination=REC&date=2027-02-10&adults=2&currency=BRL" | Out-Null

$h = Salvar "hoteis_search" "http://localhost:8002/hotels/search?query=hotels%20in%20Recife&currency=BRL&language=pt&country=BR&check_in=2027-02-10&check_out=2027-02-17&adults=1"
Salvar "hoteis_search_2adultos" "http://localhost:8002/hotels/search?query=hotels%20in%20Recife&currency=BRL&language=pt&country=BR&check_in=2027-02-10&check_out=2027-02-17&adults=2" | Out-Null
Salvar "autocomplete" "http://localhost:8002/places/autocomplete?query=Recife&language=pt" | Out-Null

if ($h) {
    try {
        $j = $h | ConvertFrom-Json
        $id = $j.results[0].id
        Write-Host "Primeiro hotel: $($j.results[0].name) (id: $id)"
        $q = [uri]::EscapeDataString($id)
        $estadia = "check_in=2027-02-10&check_out=2027-02-17&adults=1&currency=BRL&language=pt&country=BR"
        Salvar "hoteis_details" "http://localhost:8002/hotels/details?hotel=$q&$estadia" | Out-Null
        Salvar "hoteis_prices"  "http://localhost:8002/hotels/prices?hotel=$q&$estadia" | Out-Null
        # photos e reviews NAO aceitam check_in/check_out/adults/currency (retornam 400)
        Salvar "hoteis_photos"  "http://localhost:8002/hotels/photos?hotel=$q&language=pt&country=BR" | Out-Null
        Salvar "hoteis_reviews" "http://localhost:8002/hotels/reviews?hotel=$q&language=pt&country=BR&limit=5" | Out-Null
    } catch { Write-Host "Nao consegui extrair o primeiro hotel: $($_.Exception.Message)" -ForegroundColor Yellow }
}
Write-Host "`nConcluido. Arquivos em: $out" -ForegroundColor Cyan
