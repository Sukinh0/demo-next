# Coletor de voos — Next Destinos

Programa que atualiza os valores de referência de voos do site, usando o **internet da própria
agência**. A frequência (todo dia, a cada 3 dias ou semanal), o horário, as rotas e a janela de datas
são definidos no painel do site (`/admin.html`).

## Para a agência (Windows)
1. Baixe `coletor-next.exe` em: https://github.com/Sukinh0/demo-next/releases/tag/coletor-latest
2. Dê dois cliques. Na primeira vez ele pergunta o **endereço do site** e o **token** (enviados pela equipe técnica).
   Os dados ficam salvos ao lado do programa.
3. Deixe a janela aberta e o computador ligado. Ele confere o painel a cada minuto e atualiza no horário
   escolhido; se o computador estava desligado no horário, atualiza assim que voltar, no mesmo dia.
4. Para pedir uma atualização na hora, use o botão "Atualizar agora" no painel.

Se o Windows exibir o aviso "o Windows protegeu o computador", clique em **Mais informações → Executar assim mesmo**
(o programa não é assinado digitalmente).

## Para a equipe técnica (rodar pelo código)
```
pip install -r coletor/requirements.txt
set SERVER_URL=https://demo-next.kndevs.tech
set INGEST_TOKEN=<token>
python coletor/coletor.py
```
No servidor: variáveis `INGEST_TOKEN`, `ADMIN_PASSWORD`, `DATA_DIR=/data` e volume persistente em `/data`.
