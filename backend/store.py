"""Armazenamento em arquivos (sem banco de dados): configuracao do coletor e cache de voos.

Tudo fica em DATA_DIR (no servidor, um volume persistente). Gravacao atomica.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

DATA_DIR = Path(os.getenv("DATA_DIR") or (Path(__file__).resolve().parent.parent / "data"))
CONFIG_FILE = DATA_DIR / "config.json"
FLIGHTS_DIR = DATA_DIR / "flights"
_lock = threading.Lock()

DEFAULT_SETTINGS = {"frequency_days": 1, "hours": [3], "window_days": 30, "run_now_at": None}
FREQUENCIES = (1, 3, 7)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return default


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- configuracao
def _settings(cfg: dict) -> dict:
    saved = dict(cfg.get("settings") or {})
    if "hours" not in saved and "hour" in saved:  # configuracao antiga (um unico horario)
        saved["hours"] = [saved["hour"]]
    saved.pop("hour", None)
    return {**DEFAULT_SETTINGS, **saved}


def get_config() -> dict:
    with _lock:
        cfg = _read(CONFIG_FILE, {})
    return {
        "settings": _settings(cfg),
        "routes": cfg.get("routes") or [],
        "status": cfg.get("status") or {},
    }


def _save(cfg: dict) -> None:
    _write(CONFIG_FILE, cfg)


def update_config(settings: dict, routes: list) -> dict:
    with _lock:
        cfg = _read(CONFIG_FILE, {})
        cur = _settings(cfg)
        cur.update(settings)
        cfg["settings"], cfg["routes"] = cur, routes
        _save(cfg)
    return get_config()


def request_run_now() -> None:
    with _lock:
        cfg = _read(CONFIG_FILE, {})
        cur = _settings(cfg)
        cur["run_now_at"] = _now()
        cfg["settings"] = cur
        _save(cfg)


def set_status(status: dict) -> None:
    with _lock:
        cfg = _read(CONFIG_FILE, {})
        cfg["status"] = {**(cfg.get("status") or {}), **status, "reported_at": _now()}
        _save(cfg)


# ------------------------------------------------------------------ cache voos
def _key(o: str, d: str, day: str, adults: int) -> Path:
    return FLIGHTS_DIR / f"{o}_{d}_{day}_{adults}.json"


def put_flights(o: str, d: str, day: str, adults: int, raw: list) -> None:
    with _lock:
        _write(_key(o, d, day, adults), {"fetched_at": _now(), "raw": raw})


def get_flights(o: str, d: str, day: str, adults: int) -> Optional[dict]:
    data = _read(_key(o, d, day, adults), None)
    if isinstance(data, dict) and isinstance(data.get("raw"), list) and data.get("fetched_at"):
        return data
    return None


def cache_stats() -> dict:
    files = list(FLIGHTS_DIR.glob("*.json")) if FLIGHTS_DIR.exists() else []
    times = [f.stat().st_mtime for f in files]
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")  # noqa: E731
    return {"entries": len(files), "oldest": iso(min(times)) if times else None,
            "newest": iso(max(times)) if times else None}
