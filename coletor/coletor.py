"""Coletor de voos da Next Destinos.

Roda em um computador com IP residencial (mini PC). Consulta o Google Flights
pelo servico local de voos, e envia os resultados ao servidor do site.
A frequencia, o horario, as rotas e a janela de datas vem do painel (/admin.html).

Configuracao: na primeira execucao o programa pergunta o endereco do site e o token
e guarda em "coletor-config.json" (ao lado do programa). Tambem aceita as variaveis
de ambiente SERVER_URL e INGEST_TOKEN. FLIGHTS_PROXY (opcional) define um proxy.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(__file__).resolve().parent.parent
BASE = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent  # onde ficam config e estado
STATE_FILE = BASE / "estado.json"
CONFIG_FILE = BASE / "coletor-config.json"
SERVER = ""
TOKEN = ""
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


def start_local_service() -> None:
    """Sobe o servico de voos dentro do proprio programa (thread), em 127.0.0.1."""
    if os.getenv("FLIGHTS_SERVICE_URL"):
        return  # servico ja esta rodando por fora
    import uvicorn
    if not FROZEN:
        sys.path.insert(0, str(ROOT / "teste-fast-flights"))
    import main as flights_service  # teste-fast-flights/main.py
    server_ = uvicorn.Server(uvicorn.Config(flights_service.app, host="127.0.0.1", port=8011, log_level="warning"))
    threading.Thread(target=server_.run, daemon=True).start()
    for _ in range(40):
        try:
            if httpx.get(LOCAL_URL + "/", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.5)
    raise RuntimeError("O servico local de voos nao iniciou.")


def load_config() -> None:
    """Le endereco e token (ambiente -> arquivo -> pergunta na primeira execucao)."""
    global SERVER, TOKEN
    saved: dict = {}
    try:
        saved = json.loads(CONFIG_FILE.read_text("utf-8"))
    except (OSError, ValueError):
        pass
    SERVER = (os.getenv("SERVER_URL") or saved.get("server_url") or "").strip().rstrip("/")
    TOKEN = (os.getenv("INGEST_TOKEN") or saved.get("token") or "").strip()
    if (not SERVER or not TOKEN) and sys.stdin and sys.stdin.isatty():
        print("Primeira execucao: informe os dados que a equipe tecnica enviou.")
        SERVER = input("Endereco do site (ex.: https://demo-next.kndevs.tech): ").strip().rstrip("/")
        TOKEN = input("Token do coletor: ").strip()
        CONFIG_FILE.write_text(json.dumps({"server_url": SERVER, "token": TOKEN}), "utf-8")
        print(f"Dados salvos em {CONFIG_FILE.name}.")
    if SERVER and not SERVER.startswith("http"):
        SERVER = "https://" + SERVER


DEFAULT_GROUPS = {"SAO": ["GRU", "CGH", "VCP"], "RIO": ["GIG", "SDU"], "BUE": ["EZE", "AEP"],
                  "NYC": ["JFK", "EWR", "LGA"], "PAR": ["CDG", "ORY"], "LON": ["LHR", "LGW"]}


def is_due(cfg: dict, st: dict, now: datetime) -> str | None:
    s = cfg["settings"]
    run_now = s.get("run_now_at")
    if run_now and run_now > st.get("run_now_seen", ""):
        return "run_now"
    hours = sorted(int(h) for h in (s.get("hours") or [s.get("hour", 3)]))
    slots = [now.replace(hour=h, minute=0, second=0, microsecond=0) for h in hours if h <= now.hour]
    if not slots:
        return None  # ainda nao chegou o primeiro horario de hoje
    last_iso = st.get("last_run_at")
    if not last_iso:
        return "schedule"
    last = datetime.fromisoformat(last_iso).astimezone(BRT)
    if last >= slots[-1]:
        return None  # ja rodou neste horario
    days = (now.date() - last.date()).days
    # no dia de uma rodada, os demais horarios tambem rodam; nos outros dias vale a frequencia
    return "schedule" if days == 0 or days >= int(s["frequency_days"]) else None


def jobs(cfg: dict) -> list[tuple[str, str, str, int]]:
    window = int(cfg["settings"]["window_days"])
    groups = cfg.get("groups") or DEFAULT_GROUPS
    expand = lambda c: groups.get(c, [c])  # noqa: E731
    today = datetime.now(BRT).date()
    out, seen = [], set()
    for r in cfg["routes"]:
        legs = [(r["origin"], r["destination"])]
        if r.get("both_ways"):
            legs.append((r["destination"], r["origin"]))
        for a, b in legs:
            for o in expand(a):
                for d in expand(b):
                    if o == d:
                        continue
                    for i in range(1, window + 1):
                        job = (o, d, (today + timedelta(days=i)).isoformat(), int(r.get("adults", 1)))
                        if job not in seen:
                            seen.add(job)
                            out.append(job)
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
    load_config()
    if not SERVER or not TOKEN:
        sys.exit("Faltam o endereco do site e o token (veja coletor/README.md).")
    try:
        server("GET", "/api/collector/config")
    except httpx.HTTPStatusError as e:
        sys.exit(f"O servidor recusou os dados ({e.response.status_code}). Confira o endereco e o token em {CONFIG_FILE.name}.")
    except httpx.HTTPError as e:
        sys.exit(f"Nao consegui falar com o servidor: {e}")
    start_local_service()
    log("Coletor ativo. Mantenha esta janela aberta. Verificando o painel a cada 1 minuto.")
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


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except SystemExit as e:
        print(e.code if isinstance(e.code, str) else "")
        if FROZEN:
            input("Pressione Enter para fechar.")
        raise
