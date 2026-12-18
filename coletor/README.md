# Coletor de voos (mini PC)

Atualiza o cache de voos do site em horário programado, a partir de um IP residencial.
A frequência (todo dia, a cada 3 dias ou semanal), o horário, as rotas e a janela de datas
são definidos pela agência em `https://SEU-SITE/admin.html`.

## Instalar (uma vez)
```
git clone https://github.com/Sukinh0/demo-next.git && cd demo-next
python -m venv .venv && .venv\Scripts\activate      (Linux: source .venv/bin/activate)
pip install -r coletor/requirements.txt
```

## Rodar
```
set SERVER_URL=https://demo-next.kndevs.tech
set INGEST_TOKEN=<o mesmo token do servidor>
python coletor/coletor.py
```
(Linux: `export` no lugar de `set`.) Deixe a janela aberta; o coletor confere o painel a cada minuto
e, se o PC estava desligado no horário, atualiza assim que voltar no mesmo dia.

## No servidor (Coolify)
Variáveis de ambiente do app: `INGEST_TOKEN` (segredo do coletor), `ADMIN_PASSWORD` (senha do painel)
e `DATA_DIR=/data` com um volume persistente montado em `/data`.
