"""Coletor de voos da Next Destinos.

Roda em um computador com IP residencial (mini PC). Consulta o Google Flights
pelo servico local de voos, e envia os resultados ao servidor do site.
A frequencia, o horario, as rotas e a janela de datas vem do painel (/admin.html).

Variaveis de ambiente:
  SERVER_URL     endereco do site, ex.: https://demo-next.kndevs.tech
  INGEST_TOKEN   mesmo valor configurado no servidor
  FLIGHTS_PROXY  (opcional) proxy para o servico de voos
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = Path(__file__).resolve().parent / "estado.json"
SERVER = os.getenv("SERVER_URL", "").rstrip("/")
TOKEN = os.getenv("INGEST_TOKEN", "")
LOCAL_URL = os.getenv("FLIGHTS_SERVICE_URL", "http://127.0.0.1:8011").rstrip("/")
BRT = timezone(timedelta(hours=-3))  # Brasil sem horario de verao
POLL_SECONDS = 60


def log(msg: str) -> None:
    print(f"[{datetime.now(BRT):%d/%m %H:%M:%S}] {msg}", flush=True)


def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(st: dict) -> None:
    STATE_FILE.write_text(json.dumps(st), "utf-8")


def server(method: str, path: str, **kw):
    r = httpx.request(method, SERVER + path, headers={"X-Ingest-Token": TOKEN}, timeout=30, **kw)
    r.raise_for_status()
    return r.json()


def start_local_service() -> subprocess.Popen | None:
    if os.getenv("FLIGHTS_SERVICE_URL"):
        return None  # servico ja esta rodando por fora
    env = {**os.environ}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8011"],
                         cwd=str(ROOT / "teste-fast-flights"), env=env)
    for _ in range(40):
        try:
            if httpx.get(LOCAL_URL + "/", timeout=2).status_code == 200:
                return p
        except httpx.HTTPError:
            time.sleep(1)
    raise RuntimeError("Servico local de voos nao iniciou.")


def is_due(cfg: dict, st: dict, now: datetime) -> str | None:
    s = cfg["settings"]
    run_now = s.get("run_now_at")
    if run_now and run_now > st.get("run_now_seen", ""):
        return "run_now"
    if now.hour < int(s["hour"]):
        return None
    last = st.get("last_run_at")
    if not last:
        return "schedule"
    days = (now.date() - datetime.fromisoformat(last).astimezone(BRT).date()).days
    return "schedule" if days >= int(s["frequency_days"]) else None


def jobs(cfg: dict) -> list[tuple[str, str, str, int]]:
    window = int(cfg["settings"]["window_days"])
    today = datetime.now(BRT).date()
    out = []
    for r in cfg["routes"]:
        pairs = [(r["origin"], r["destination"])]
        if r.get("both_ways"):
            pairs.append((r["destination"], r["origin"]))
        for o, d in pairs:
            for i in range(1, window + 1):
                out.append((o, d, (today + timedelta(days=i)).isoformat(), int(r.get("adults", 1))))
    return out


def run(cfg: dict, st: dict, reason: str) -> None:
    todo = jobs(cfg)
    log(f"Iniciando atualizacao ({reason}): {len(todo)} consultas.")
    ok = failed = 0
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def report(running: bool, msg: str = "") -> None:
        try:
            server("POST", "/api/collector/status", json={"running": running, "done": ok + failed, "total": len(todo),
                                                          "ok": ok, "failed": failed, "message": msg,
                                                          **({} if running else {"last_run_at": started})})
        except httpx.HTTPError as e:
            log(f"Aviso: nao consegui reportar status ({e}).")

    report(True)
    for i, (o, d, day, n) in enumerate(todo, 1):
        try:
            r = httpx.get(LOCAL_URL + "/flights", params={"origin": o, "destination": d, "date": day, "adults": n,
                                                          "currency": "BRL"}, timeout=240)
            data = r.json() if r.status_code == 200 else None
            if isinstance(data, list) and data:
                server("POST", "/api/collector/ingest", json={"origin": o, "destination": d, "date": day, "adults": n, "raw": data})
                ok += 1
            else:
                failed += 1
                log(f"Sem resultado: {o}->{d} {day} (HTTP {r.status_code})")
        except (httpx.HTTPError, ValueError) as e:
            failed += 1
            log(f"Falha: {o}->{d} {day}: {e}")
        if i % 25 == 0:
            report(True)
            log(f"Progresso: {i}/{len(todo)} (ok {ok}, falhas {failed})")
    msg = "" if todo else "Nenhuma rota cadastrada."
    report(False, msg)
    st["last_run_at"] = started
    if cfg["settings"].get("run_now_at"):
        st["run_now_seen"] = cfg["settings"]["run_now_at"]
    save_state(st)
    log(f"Concluido: {ok} ok, {failed} sem resultado.")


def main() -> None:
    if not SERVER or not TOKEN:
        sys.exit("Defina SERVER_URL e INGEST_TOKEN (veja coletor/README.md).")
    proc = start_local_service()
    log("Coletor ativo. Verificando o painel a cada 1 minuto.")
    try:
        while True:
            try:
                cfg = server("GET", "/api/collector/config")
                st = load_state()
                reason = is_due(cfg, st, datetime.now(BRT))
                if reason:
                    run(cfg, st, reason)
            except httpx.HTTPError as e:
                log(f"Servidor indisponivel: {e}")
            time.sleep(POLL_SECONDS)
    finally:
        if proc:
            proc.terminate()


if __name__ == "__main__":
    main()
