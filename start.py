"""Sobe os três processos do protótipo em um único container/servidor.

  - Voos   (Fast Flights)        127.0.0.1:8001  (interno)
  - Hotéis (Google Hotels)       127.0.0.1:8002  (interno)
  - Backend + frontend           0.0.0.0:$PORT   (público, padrão 8003)

Uso: python start.py
Se o backend encerrar, o script encerra todos. Se um serviço interno cair,
ele é reiniciado (o backend continua atendendo; o modo demonstração funciona sem eles).
"""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable
PORT = os.getenv("PORT", "8003")

SERVICES = {
    "voos": dict(cwd=ROOT / "teste-fast-flights",
                 cmd=[PY, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8001"], env={}),
    "hoteis": dict(cwd=ROOT / "hotel-api", cmd=[PY, "run.py"],
                   env={"PORT": "8002", "HOST": "127.0.0.1"}),
}
BACKEND = [PY, "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", PORT]

procs = {}


def launch(name, spec):
    env = {**os.environ, **spec["env"]}
    procs[name] = subprocess.Popen(spec["cmd"], cwd=spec["cwd"], env=env)
    print(f"[start] {name} iniciado (pid {procs[name].pid})", flush=True)


def shutdown(*_):
    for p in procs.values():
        if p.poll() is None:
            p.terminate()
    sys.exit(0)


signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)

for n, s in SERVICES.items():
    launch(n, s)
# Os serviços internos ficam em 127.0.0.1; o backend os alcança pelas URLs padrão.
procs["backend"] = subprocess.Popen(BACKEND, cwd=ROOT, env=os.environ.copy())
print(f"[start] backend iniciado na porta {PORT}", flush=True)

while True:
    time.sleep(3)
    if procs["backend"].poll() is not None:
        print("[start] backend encerrou; finalizando.", flush=True)
        shutdown()
    for n, s in SERVICES.items():
        if procs[n].poll() is not None:
            print(f"[start] {n} caiu (código {procs[n].returncode}); reiniciando em 5s", flush=True)
            time.sleep(5)
            launch(n, s)
