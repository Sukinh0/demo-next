# Next Destinos — Protótipo de plataforma de viagens

Prova de conceito que integra duas ferramentas open source de consulta de viagens:

- **Fast Flights** (passagens aéreas) — porta `8001`
- **Google Hotels Scraper** (hospedagens, preços e fotos) — porta `8002`

O usuário pesquisa voos, hotéis ou pacotes (voo + hotel), compara valores, seleciona opções, vê o resumo da viagem atualizado automaticamente e pode solicitar a cotação pelo WhatsApp da agência (ou copiá-la).

> Protótipo demonstrativo. Não há cadastro, login, pagamento, reserva, emissão de passagens, banco de dados ou IA.

Tecnologias: HTML5, CSS3, JavaScript puro, Python, FastAPI e `httpx`.

## Estrutura

```
next-destinos/
├── frontend/              # index.html, css/style.css, js/script.js, assets/
├── backend/
│   ├── main.py            # FastAPI: API de integração + serve o frontend (porta 8003)
│   └── demo_data/         # respostas reais salvas (modo demonstração)
├── requirements.txt
├── iniciar.ps1            # inicia o protótipo no Windows
├── inspecionar-apis.ps1   # salva respostas reais das APIs em analise/
├── teste-fast-flights/    # serviço de voos (porta 8001)
├── hotel-api/             # serviço de hotéis (porta 8002)
└── analise/               # respostas brutas das APIs (não versionado)
```

## Como executar (Windows / PowerShell)

Requisito: Python 3.10+ (recomendado 3.12) com "Add to PATH".

Se o PowerShell bloquear scripts: `Set-ExecutionPolicy -Scope Process Bypass`.

### 1) Serviço de voos (porta 8001)

```powershell
cd teste-fast-flights
.\instalar.ps1        # somente na primeira vez (cria .venv e instala fast-flights, fastapi, uvicorn)
.\iniciar-voos.ps1    # python -m uvicorn main:app --reload --port 8001
```

Teste: <http://localhost:8001/flights?origin=GRU&destination=REC&date=2027-02-10&adults=1&currency=BRL>

### 2) Serviço de hotéis (porta 8002)

```powershell
cd hotel-api
.\instalar.ps1        # somente na primeira vez (cria .venv e instala as dependências)
.\iniciar-hoteis.ps1  # inicia em http://localhost:8002 (somente máquina local)
```

Teste: <http://localhost:8002/health>

Mantenha cada serviço em seu próprio terminal. A pasta `hotel-api` é o pacote original (licença MIT, em `hotel-api/LICENSE`) com porta 8002 e bind em `127.0.0.1`.

### 3) Protótipo (porta 8003)

```powershell
.\iniciar.ps1                                   # padrão
.\iniciar.ps1 -Whatsapp 5581999999999 -Abrir    # com o número da agência e abrindo o navegador
.\iniciar.ps1 -Demo                             # força o modo demonstração
```

O script verifica as portas 8001 e 8002 (e avisa se alguma estiver fora), cria o `.venv` e instala as dependências na primeira vez, e inicia o backend. **Não encerra processos nem altera outras aplicações.** Acesse **<http://localhost:8003>**.

## Configuração

Variáveis de ambiente (todas opcionais):

| Variável | Padrão | Função |
|---|---|---|
| `WHATSAPP_NUMBER` | vazio | Número oficial (só dígitos, DDI+DDD). Vazio = só o botão "Copiar cotação"; nenhum número fictício é usado. |
| `FLIGHTS_API_URL` | `http://127.0.0.1:8001` | Endereço do serviço de voos |
| `HOTELS_API_URL` | `http://127.0.0.1:8002` | Endereço do serviço de hotéis |
| `FLIGHTS_TIMEOUT` / `HOTELS_TIMEOUT` | `90` / `60` (s) | Timeout das consultas externas |
| `NEXT_DEMO` | vazio | `1` força o modo demonstração |

O usuário **nunca** informa URLs: os endereços dos serviços são fixos no servidor.

### Imagem do banner

O banner usa `frontend/assets/hero.jpg` se existir; senão usa a ilustração `hero.svg` incluída. Para usar uma fotografia oficial, copie-a como `frontend/assets/hero.jpg` (somente imagens autorizadas).

## Modo demonstração

Ative pelo seletor "Modo demonstração" (ou `-Demo`). Usa respostas reais salvas em `backend/demo_data/` (consulta original de **17/12/2026**), com faixa visível "MODO DEMONSTRAÇÃO — Dados previamente consultados". Os dados **nunca se misturam** com consultas ao vivo (ao alternar, resultados e seleções são limpos).

Cenário disponível: voos GRU→REC em 10/02/2027 e REC→GRU em 17/02/2027; hotéis em Recife de 10/02/2027 a 17/02/2027, 1 adulto. O botão "Carregar cenário de exemplo" preenche o formulário. Detalhes completos do hotel existem apenas para o primeiro resultado (Hotel Atlante Plaza). Outras pesquisas retornam "sem dados de demonstração".

Se algum serviço estiver fora, a página exibe um aviso e oferece ativar o modo demonstração.

## API do backend

| Endpoint | Descrição |
|---|---|
| `GET /api/health` | Estado do backend e dos dois serviços |
| `GET /api/config` | Número do WhatsApp configurado e cenário demo |
| `GET /api/flights?origin&destination&date&adults&currency` | Voos de **um sentido**, normalizados |
| `GET /api/hotels?query&check_in&check_out&adults&currency&page` | Pesquisa de hospedagens |
| `GET /api/hotels/details?hotel&check_in&check_out&adults` | Detalhes (sob demanda) |
| `GET /api/hotels/prices?hotel&check_in&check_out&adults` | Preços por fornecedor |
| `GET /api/hotels/photos?hotel` | Fotografias |

Todas aceitam `demo=true`. Erros seguem o formato `{"ok": false, "error": {"code", "message"}}` com códigos `invalid_params` (422), `timeout` (504), `unavailable` (503), `upstream_error` (502), `no_demo_data` (404).

## Estruturas confirmadas com respostas reais

**Voos** (`GET /flights`): array na raiz; cada item tem `price` (número), `airlines[]`, `flights[]` (trechos com `from_airport{name,code}`, `to_airport`, `departure{date:[a,m,d],time:[h,m]}`, `arrival`, `duration` em minutos, `plane_type`) e `carbon{emission,typical_on_route}` (gramas).

**Hotéis** (`GET /hotels/search`): objeto com `results[]` (20 por página), `place`, `stay`, `total_pages`. Cada hotel traz `id`, `name`, `hotel_class`, `rating`, `reviews_count`, `thumbnail`, `images[]`, `amenities[]`, `nearby[]`, `price{nightly, total_with_taxes_and_fees, base_price, taxes, fees}`.

### Decisões e cuidados com os dados

1. **Moeda dos voos não é informada pela API.** BRL é apenas *solicitada*. A interface rotula os valores como "preço estimado*" e avisa que a moeda não pode ser confirmada. O total soma esses valores como retornados, com a ressalva exibida no resumo.
2. **Passageiros nos voos:** não foi confirmado se o preço cobre todos os adultos, então o valor **não é multiplicado** (aviso exibido quando adultos > 1).
3. **Duração dos voos:** calculada da saída do 1º trecho à chegada do último, em UTC, usando uma tabela de fusos de aeroportos brasileiros (sem horário de verão). Fora da tabela, soma trechos + conexões e marca como estimada ("~"). Origem = 1º trecho; destino final = último trecho.
4. **Ida e volta:** duas consultas independentes (a volta com origem/destino invertidos); a interface avisa que a soma não é necessariamente uma tarifa oficial de ida e volta.
5. **Preço do hotel:** a API devolve `price.total.amount` com erro de formato (`"R$ 3.276"` vira `3.276`). O backend usa `total_with_taxes_and_fees` para o total e `nightly.amount` para a diária. O valor é o do **quarto** para o período e os adultos pesquisados; não é multiplicado nem por diárias nem por pessoas.
6. **Tarifas por fornecedor (`/hotels/prices`)** retornaram, nos testes, outro período (1 diária em 22/12/2026) em vez do pesquisado. O backend compara as datas (`dates_match`) e o modal exibe um aviso. Essas tarifas servem só para comparar fornecedores; a estimativa usa o valor da pesquisa.
7. **Codificação:** as APIs não enviam `charset`; o backend decodifica como UTF-8 explicitamente.

## Pendências a confirmar

- **Voos com 2+ adultos** retornaram erro 500 no serviço 8001 no teste (1 adulto funciona). Se ocorrer, a tela mostra o erro com botão "Tentar novamente". Para diagnosticar, veja o traceback no terminal do serviço de voos.
- **`/hotels/photos` e `/hotels/reviews`:** o primeiro teste enviou parâmetros em excesso (400). O `inspecionar-apis.ps1` foi corrigido; a estrutura de `photos` ainda não foi confirmada, por isso o backend extrai as URLs de imagem de forma tolerante e o modal usa as fotos de `details` se `photos` falhar. A rota de avaliações não é usada na interface.
- Número oficial de WhatsApp da agência (`WHATSAPP_NUMBER`) e logotipo oficial (hoje, o nome em texto).

## Aviso legal

Os dados vêm de ferramentas de scraping, não de APIs oficiais. A utilização comercial dos dados, preços e fotografias deve ser validada (termos das fontes e direitos de imagem) antes de uma implantação definitiva. Os serviços 8001 e 8002 não possuem autenticação: mantenha-os acessíveis apenas na máquina local.

## Correção no serviço de voos (17/12/2026)

- A biblioteca `fast-flights` lia só "Outros voos" do Google e descartava os "Principais voos" (`payload[2]`), que costumam ser os mais baratos. O `teste-fast-flights/main.py` agora junta os dois grupos, sem alterar a biblioteca. O arquivo original ficou em `main.py.original`.
- O Google às vezes responde "sem dados" de forma intermitente. O serviço tenta até 3 vezes e, se continuar falhando, devolve erro claro (404), que o protótipo mostra como "serviço não retornou resultados, tente novamente".
- Verificado com o Google Flights: GRU→REC (15 voos), REC→GRU (16 voos), CGH→CNF (22 voos), mesmos horários e preços.
- O preço devolvido para N adultos é o **total do grupo** (cresce com o número de adultos); o protótipo não multiplica.
- Os dados do modo demonstração foram completados com os voos que faltavam.
- Para aplicar: o serviço 8001 recarrega sozinho (`--reload`); reinicie o `iniciar.ps1` (porta 8003) para carregar o backend novo.

## Correção no serviço de hotéis (17/12/2026)

- Em `hotel-api/google_hotels/refs.py`, o `ts_param` enviava sempre "1 noite" ao Google. Por isso `/hotels/prices` (preços por fornecedor) voltava com a janela padrão (ex.: 22–23/12) e não com a estadia pedida. Agora a duração é calculada a partir das datas. O original ficou em `refs.py.original`.
- A busca (`/hotels/search`) não era afetada: preços, totais, notas e avaliações conferem com o Google Hotels.
- Para aplicar: reinicie o serviço de hotéis (`iniciar-hoteis.ps1`, porta 8002). Depois disso o aviso "tarifas retornadas para outra data" deve sumir da janela de detalhes.
- Os dados de demonstração de preços por fornecedor (`backend/demo_data/hotel_prices.json`) foram capturados antes da correção e ainda mostram a janela de 22–23/12; podem ser recapturados com `inspecionar-apis.ps1` depois de reiniciar o serviço.

## Deploy (Coolify / servidor próprio)

Um único serviço sobe tudo (`start.py`): backend + frontend na porta pública `PORT` (padrão 8003) e os serviços de voos (8001) e hotéis (8002) apenas internos.

- Build: `Dockerfile` na raiz (ou Nixpacks com `pip install -r requirements-deploy.txt` e start `python start.py`).
- Porta exposta: **8003**.
- Variáveis opcionais: `WHATSAPP_NUMBER` (somente dígitos, ex.: `5581999999999`), `AGENCY_NAME`, `NEXT_DEMO=1` (força o modo demonstração).

## Cache de voos, coletor e painel de rotas
- `GET /api/flights` usa, nesta ordem: cache recente → consulta ao vivo → último valor guardado (aviso "consultado em dd/mm às hh:mm").
- Painel da agência: `/admin.html` (frequência: todo dia / a cada 3 dias / semanal, horário, janela de datas e rotas).
- Coletor (mini PC com IP residencial): veja `coletor/README.md`.
- Variáveis no servidor: `INGEST_TOKEN`, `ADMIN_PASSWORD`, `DATA_DIR=/data` (volume persistente em `/data`).
