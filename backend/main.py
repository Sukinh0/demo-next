"""Next Destinos - Backend de integracao (prototipo).

Serve o frontend estatico e expoe endpoints /api/* que consultam os dois
servicos locais (Fast Flights e Google Hotels Scraper), validam os
parametros, normalizam as respostas e tratam erros.

As estruturas JSON usadas aqui foram confirmadas com respostas reais das APIs
(ver README, secao "Estruturas confirmadas").

Execucao:  python -m uvicorn backend.main:app --port 8003   (a partir da raiz)
"""
from __future__ import annotations

import asyncio
import hashlib
import time
import hmac
import json
import os
import re
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

try:
    from . import store
    from .airports import GROUPS, pairs as airport_pairs
except ImportError:  # executado fora do pacote
    import store  # type: ignore
    from airports import GROUPS, pairs as airport_pairs  # type: ignore

# ---------------------------------------------------------------------------
# Configuracao (centralizada; pode ser alterada por variaveis de ambiente)
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
DEMO_DIR = Path(__file__).resolve().parent / "demo_data"

FLIGHTS_URL = os.getenv("FLIGHTS_API_URL", "http://127.0.0.1:8001").rstrip("/")
HOTELS_URL = os.getenv("HOTELS_API_URL", "http://127.0.0.1:8002").rstrip("/")
FLIGHTS_TIMEOUT = float(os.getenv("FLIGHTS_TIMEOUT", "120"))
HOTELS_TIMEOUT = float(os.getenv("HOTELS_TIMEOUT", "60"))
AGENCY_NAME = os.getenv("AGENCY_NAME", "Next Destinos")
# Numero oficial da agencia (somente digitos, com DDI+DDD, ex.: 5511999999999).
# Se vazio, o frontend oferece apenas "copiar cotacao".
WHATSAPP_NUMBER = re.sub(r"\D", "", os.getenv("WHATSAPP_NUMBER", ""))
# NEXT_DEMO=1 forca o modo demonstracao (dados locais) para todas as consultas.
# Segredos do coletor (envia os voos) e do painel de rotas. Sem eles, os endpoints ficam desligados.
INGEST_TOKEN = os.getenv("INGEST_TOKEN", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
DEMO_FORCED = os.getenv("NEXT_DEMO", "").strip() in {"1", "true", "True", "sim"}

IATA_RE = re.compile(r"^[A-Za-z]{3}$")
CURRENCY_RE = re.compile(r"^[A-Za-z]{3}$")
MAX_ADULTS = 8
MAX_NIGHTS = 30
DEFAULT_CURRENCY = "BRL"

# Fusos fixos (o Brasil nao tem horario de verao desde 2019). Aeroportos fora
# desta tabela nao tem o fuso confirmado -> duracao marcada como estimada.
_UTC_MINUS_3 = (
    "GRU CGH VCP REC SSA GIG SDU FLN FOR BSB MCZ CNF POA CWB NAT JPA AJU SLZ THE BEL VIX GYN "
    "LDB IGU PMW BPS IOS MII RAO UDI MGF JOI NVT IMP CXJ NQL FEC GVR JDO CAC PNZ SJP XAP "
    "CFB"
).split()
TZ_OFFSET: dict[str, int] = {code: -3 for code in _UTC_MINUS_3}
TZ_OFFSET["FEN"] = -2
TZ_OFFSET.update({c: -4 for c in ("MAO", "CGB", "CGR", "PVH", "BVB")})
TZ_OFFSET.update({c: -5 for c in ("RBR", "CZS")})

AMENITY_PT = {
    "Free Wi-Fi": "Wi-Fi grátis",
    "Wi-Fi": "Wi-Fi",
    "Air conditioning": "Ar-condicionado",
    "Free breakfast": "Café da manhã grátis",
    "Breakfast": "Café da manhã",
    "Restaurant": "Restaurante",
    "Fitness center": "Academia",
    "Accessible": "Acessível",
    "Kid-friendly": "Aceita crianças",
    "Pet-friendly": "Aceita pets",
    "Bar": "Bar",
    "Paid parking": "Estacionamento pago",
    "Free parking": "Estacionamento grátis",
    "Parking": "Estacionamento",
    "Smoke-free property": "Livre de fumo",
    "Airport shuttle": "Transfer do aeroporto",
    "Kitchen in some rooms": "Cozinha em alguns quartos",
    "Kitchen in rooms": "Cozinha nos quartos",
    "Paid breakfast": "Café da manhã pago",
    "Pool": "Piscina",
    "Spa": "Spa",
    "Beach access": "Acesso à praia",
    "Room service": "Serviço de quarto",
    "Hot tub": "Hidromassagem",
    "Laundry service": "Lavanderia",
}
TOPIC_PT = {
    "Service": "Atendimento", "Property": "Propriedade", "Breakfast": "Café da manhã",
    "Nature and outdoor activities": "Natureza e atividades ao ar livre", "Rooms": "Quartos",
    "Location": "Localização", "Cleanliness": "Limpeza", "Value": "Custo-benefício",
    "Wi-Fi": "Wi-Fi", "Pool": "Piscina", "Food": "Comida", "Beach": "Praia",
    "Bed": "Cama", "Bathroom": "Banheiro", "Noise": "Ruído", "Parking": "Estacionamento",
    "Staff": "Equipe", "Sleep": "Sono", "Accessibility": "Acessibilidade", "Amenities": "Comodidades", "Restaurants": "Restaurantes", "Shopping": "Compras", "Dining": "Refeições", "Spa": "Spa", "Gym": "Academia",
}
MODE_PT = {"walking": "a pé", "driving": "de carro", "transit": "de transporte público", "cycling": "de bicicleta"}


# ---------------------------------------------------------------------------
# Erros padronizados
# ---------------------------------------------------------------------------
class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, detail: Any = None):
        self.status, self.code, self.message, self.detail = status, code, message, detail


def err_response(status: int, code: str, message: str, detail: Any = None) -> JSONResponse:
    body: dict[str, Any] = {"ok": False, "error": {"code": code, "message": message}}
    if detail:
        body["error"]["detail"] = detail
    return JSONResponse(body, status_code=status)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient(headers={"Accept": "application/json"})
    yield
    await app.state.http.aclose()


app = FastAPI(title="Next Destinos - Backend de integração", lifespan=lifespan)


@app.exception_handler(ApiError)
async def _api_error(_: Request, exc: ApiError):
    return err_response(exc.status, exc.code, exc.message, exc.detail)


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError):
    fields = [".".join(str(p) for p in e["loc"] if p != "query") for e in exc.errors()]
    return err_response(422, "invalid_params", "Parâmetros inválidos: " + ", ".join(fields), fields)


@app.exception_handler(Exception)
async def _unexpected(_: Request, exc: Exception):
    return err_response(500, "internal_error", "Erro inesperado no servidor do protótipo.", type(exc).__name__)


# ---------------------------------------------------------------------------
# Validacao
# ---------------------------------------------------------------------------
def v_iata(value: str, field: str) -> str:
    if not value or not IATA_RE.match(value.strip()):
        raise ApiError(422, "invalid_params", f"Código IATA inválido em '{field}'.", field)
    return value.strip().upper()


def v_date(value: str, field: str, allow_past: bool = False) -> date:
    try:
        d = date.fromisoformat(value or "")
    except ValueError:
        raise ApiError(422, "invalid_params", f"Data inválida em '{field}' (use AAAA-MM-DD).", field)
    if not allow_past and d < date.today():
        raise ApiError(422, "invalid_params", f"A data em '{field}' não pode estar no passado.", field)
    return d


def v_adults(value: int) -> int:
    if not 1 <= value <= MAX_ADULTS:
        raise ApiError(422, "invalid_params", f"Quantidade de adultos deve estar entre 1 e {MAX_ADULTS}.", "adults")
    return value


def v_currency(value: str) -> str:
    if not CURRENCY_RE.match(value or ""):
        raise ApiError(422, "invalid_params", "Moeda inválida.", "currency")
    return value.upper()


def v_stay(check_in: str, check_out: str) -> tuple[date, date, int]:
    ci, co = v_date(check_in, "check_in"), v_date(check_out, "check_out")
    nights = (co - ci).days
    if nights < 1:
        raise ApiError(422, "invalid_params", "O check-out deve ser posterior ao check-in.", "check_out")
    if nights > MAX_NIGHTS:
        raise ApiError(422, "invalid_params", f"A hospedagem pode ter no máximo {MAX_NIGHTS} diárias.", "check_out")
    return ci, co, nights


def v_hotel_id(value: str) -> str:
    if not value or not re.fullmatch(r"[A-Za-z0-9_\-]{10,200}", value):
        raise ApiError(422, "invalid_params", "Identificador de hotel inválido.", "hotel")
    return value


# ---------------------------------------------------------------------------
# Acesso aos servicos locais (URLs fixas; o usuario nunca informa URLs)
# ---------------------------------------------------------------------------
async def upstream(request: Request, base: str, path: str, params: dict, timeout: float, name: str) -> Any:
    client: httpx.AsyncClient = request.app.state.http
    try:
        r = await client.get(base + path, params=params, timeout=timeout)
    except httpx.TimeoutException:
        raise ApiError(504, "timeout", f"O serviço de {name} demorou demais para responder (timeout de {int(timeout)}s).")
    except httpx.TransportError:
        raise ApiError(503, "unavailable", f"O serviço de {name} está indisponível. Verifique se ele está em execução.")
    if r.status_code in (400, 422):
        raise ApiError(400, "upstream_rejected", f"O serviço de {name} rejeitou os parâmetros enviados.", r.text[:300])
    if r.status_code == 404:
        raise ApiError(502, "upstream_error", f"O serviço de {name} não retornou resultados. Pode ser instabilidade temporária da fonte; tente novamente em instantes.", r.text[:300])
    if r.status_code >= 400:
        raise ApiError(502, "upstream_error", f"O serviço de {name} retornou erro HTTP {r.status_code}.", r.text[:300])
    try:
        # Decodifica explicitamente como UTF-8 (as APIs nao enviam charset).
        return json.loads(r.content.decode("utf-8"))
    except ValueError:
        raise ApiError(502, "bad_response", f"O serviço de {name} retornou uma resposta que não é JSON válido.")


def load_demo(name: str) -> Any:
    path = DEMO_DIR / name
    if not path.exists():
        raise ApiError(404, "no_demo_data", "Não há dados de demonstração para esta consulta.")
    return json.loads(path.read_text(encoding="utf-8"))


def demo_meta() -> dict:
    return load_demo("meta.json")


def demo_scenario_text() -> str:
    return ("Cenário de demonstração: voos GRU→REC em 10/02/2027 e REC→GRU em 17/02/2027, "
            "hotéis em Recife de 10/02/2027 a 17/02/2027 para 1 adulto.")


def base_meta(source: str, queried_at: Optional[str] = None) -> dict:
    meta = {"ok": True, "source": source}
    if source == "demo":
        meta["queried_at"] = demo_meta()["queried_at"]
        meta["demo_label"] = "MODO DEMONSTRAÇÃO — Dados previamente consultados"
    else:
        meta["queried_at"] = queried_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    return meta


def use_demo(flag: bool) -> bool:
    return DEMO_FORCED or flag


# ---------------------------------------------------------------------------
# Voos
# ---------------------------------------------------------------------------
def _dt(part: dict) -> datetime:
    y, m, d = part["date"][:3]
    t = part.get("time") or [0, 0]
    return datetime(y, m, d, t[0], t[1] if len(t) > 1 and t[1] is not None else 0)


def _utc(local: datetime, code: str) -> Optional[datetime]:
    off = TZ_OFFSET.get(code)
    return None if off is None else local - timedelta(hours=off)


def normalize_flight(item: dict) -> Optional[dict]:
    legs_raw = item.get("flights") or []
    if not legs_raw:
        return None
    legs = []
    for l in legs_raw:
        legs.append({
            "from": l["from_airport"]["code"], "from_name": l["from_airport"].get("name"),
            "to": l["to_airport"]["code"], "to_name": l["to_airport"].get("name"),
            "dep": _dt(l["departure"]), "arr": _dt(l["arrival"]),
            "duration": l.get("duration"), "aircraft": l.get("plane_type"),
        })
    first, last = legs[0], legs[-1]  # origem = 1o trecho; destino final = ultimo trecho

    # Camadas (conexoes), com fuso quando confirmado
    layovers, estimated = [], False
    for a, b in zip(legs, legs[1:]):
        ua, ub = _utc(a["arr"], a["to"]), _utc(b["dep"], b["from"])
        if ua and ub:
            mins = int((ub - ua).total_seconds() // 60)
        else:
            mins = int((b["dep"] - a["arr"]).total_seconds() // 60)
            estimated = True
        layovers.append({"airport": a["to"], "airport_name": a.get("to_name"), "minutes": max(mins, 0)})

    # Duracao total: partida do 1o trecho -> chegada do ultimo, em UTC
    u_dep, u_arr = _utc(first["dep"], first["from"]), _utc(last["arr"], last["to"])
    total = None
    if u_dep and u_arr and not estimated:
        total = int((u_arr - u_dep).total_seconds() // 60)
    sum_legs = sum(l["duration"] or 0 for l in legs)
    if total is None or total < sum_legs:  # fuso desconhecido ou inconsistente
        total = sum_legs + sum(x["minutes"] for x in layovers)
        estimated = True

    price = item.get("price")
    price = float(price) if isinstance(price, (int, float)) and not isinstance(price, bool) else None
    carbon = item.get("carbon") or {}
    em, ty = carbon.get("emission"), carbon.get("typical_on_route")
    airlines = list(dict.fromkeys(item.get("airlines") or []))
    key = f"{first['dep'].isoformat()}|{first['from']}|{last['to']}|{'-'.join(l['to'] for l in legs)}|{'/'.join(airlines)}|{price}"
    return {
        "id": "f_" + hashlib.sha1(key.encode()).hexdigest()[:10],
        "airlines": airlines,
        "airline": " + ".join(airlines) if airlines else "Companhia não informada",
        "origin": {"code": first["from"], "name": first.get("from_name")},
        "destination": {"code": last["to"], "name": last.get("to_name")},
        "departure": first["dep"].isoformat(timespec="minutes"),
        "arrival": last["arr"].isoformat(timespec="minutes"),
        "arrival_day_offset": (last["arr"].date() - first["dep"].date()).days,
        "duration_minutes": total,
        "duration_estimated": estimated,
        "stops": len(legs) - 1,
        "layovers": layovers,
        "aircraft": list(dict.fromkeys(l["aircraft"] for l in legs if l["aircraft"])),
        "legs": [{
            "from": l["from"], "to": l["to"], "departure": l["dep"].isoformat(timespec="minutes"),
            "arrival": l["arr"].isoformat(timespec="minutes"), "duration_minutes": l["duration"],
            "aircraft": l["aircraft"],
        } for l in legs],
        "price": price,
        # A API de voos nao informa a moeda: BRL foi apenas SOLICITADA.
        "price_currency_requested": DEFAULT_CURRENCY,
        "currency_confirmed": False,
        "carbon_kg": round(em / 1000) if isinstance(em, (int, float)) else None,
        "carbon_typical_kg": round(ty / 1000) if isinstance(ty, (int, float)) else None,
    }


def build_flights_payload(raw: Any, source: str, req: dict, queried_at: Optional[str] = None) -> dict:
    if not isinstance(raw, list):
        raise ApiError(502, "bad_response", "Formato inesperado na resposta do serviço de voos.")
    flights = [f for f in (normalize_flight(i) for i in raw) if f]
    flights.sort(key=lambda f: (f["price"] is None, f["price"] or 0, f["duration_minutes"]))
    priced = [f for f in flights if f["price"] is not None]
    cheapest = min(priced, key=lambda f: f["price"])["id"] if priced else None
    shortest = min(flights, key=lambda f: f["duration_minutes"])["id"] if flights else None
    return {**base_meta(source, queried_at), "request": req, "count": len(flights), "cheapest_id": cheapest,
            "shortest_id": shortest, "currency_requested": DEFAULT_CURRENCY, "currency_confirmed": False,
            "price_scope_confirmed": True, "flights": flights}  # preco = total do grupo (verificado: cresce com o n. de adultos)


GROUP_LIVE_MAX = int(os.getenv("GROUP_LIVE_MAX", "2"))        # consultas ao vivo por pesquisa em grupo
GROUP_LIVE_BUDGET = float(os.getenv("GROUP_LIVE_BUDGET", "80"))  # segundos


async def flights_pair(request: Request, o: str, d: str, day: str, n: int, cur: str, allow_live: bool = True):
    """Um par de aeroportos: cache recente -> ao vivo -> ultimo valor guardado.
    Retorna (raw, source, queried_at); sem cache e sem consulta ao vivo, (None, 'missing', None)."""
    use_cache = cur == DEFAULT_CURRENCY
    cached = store.get_flights(o, d, day, n) if use_cache else None
    if cached:
        max_age = (store.get_config()["settings"]["frequency_days"] + 1) * 86400
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(cached["fetched_at"])).total_seconds()
        if age <= max_age:
            return cached["raw"], "cache", cached["fetched_at"]
    if not allow_live:
        return (cached["raw"], "cache_stale", cached["fetched_at"]) if cached else (None, "missing", None)
    try:
        raw = await upstream(request, FLIGHTS_URL, "/flights",
                             {"origin": o, "destination": d, "date": day, "adults": n, "currency": cur},
                             FLIGHTS_TIMEOUT, "passagens aéreas")
    except ApiError:
        if cached:
            return cached["raw"], "cache_stale", cached["fetched_at"]
        raise
    if use_cache and isinstance(raw, list) and raw:
        store.put_flights(o, d, day, n, raw)
    return raw, "live", None


@app.get("/api/flights")
async def api_flights(request: Request, origin: str, destination: str, date: str, adults: int = 1,
                      currency: str = DEFAULT_CURRENCY, demo: bool = False):
    o, d = v_iata(origin, "origin"), v_iata(destination, "destination")
    if o == d:
        raise ApiError(422, "invalid_params", "Origem e destino não podem ser iguais.", "destination")
    day = v_date(date, "date")
    n, cur = v_adults(adults), v_currency(currency)
    req = {"origin": o, "destination": d, "date": day.isoformat(), "adults": n, "currency": cur}

    if use_demo(demo):
        scenario = demo_meta()["scenario"]["flights"]
        match = [s for s in scenario if (s["origin"], s["destination"], s["date"]) == (o, d, req["date"])]
        if not match or n != demo_meta()["scenario"]["adults"]:
            raise ApiError(404, "no_demo_data", "Sem dados de demonstração para esta pesquisa. " + demo_scenario_text())
        raw = load_demo(f"flights_{o}_{d}_{req['date']}.json")
        return build_flights_payload(raw, "demo", req)

    prs = airport_pairs(o, d)
    if not prs:
        raise ApiError(422, "invalid_params", "Origem e destino não podem ser iguais.", "destination")
    if len(prs) == 1:
        raw, source, queried_at = await flights_pair(request, prs[0][0], prs[0][1], req["date"], n, cur)
        return build_flights_payload(raw, source, req, queried_at)

    # Grupo de aeroportos (ex.: todos de SP): junta os resultados de cada par de aeroportos.
    parts, missing, last_err = [], [], None
    for a_, b_ in prs:  # 1a passada: so o que ja esta guardado
        raw, source, qa = await flights_pair(request, a_, b_, req["date"], n, cur, allow_live=False)
        (parts if raw else missing).append((raw, source, qa) if raw else (a_, b_))
    deadline = time.monotonic() + GROUP_LIVE_BUDGET
    still = []
    for i, (a_, b_) in enumerate(missing):  # 2a passada: poucas consultas ao vivo, dentro do tempo
        if i >= GROUP_LIVE_MAX or time.monotonic() > deadline:
            still.append((a_, b_))
            continue
        try:
            parts.append(await flights_pair(request, a_, b_, req["date"], n, cur))
        except ApiError as e:
            last_err = e
            still.append((a_, b_))
    if not parts:
        raise last_err or ApiError(502, "upstream_error", "Não foi possível consultar os aeroportos agora. Tente novamente em instantes.")
    sources = {p[1] for p in parts}
    source = "cache_stale" if "cache_stale" in sources else ("cache" if "cache" in sources else "live")
    times = [p[2] for p in parts if p[2]]
    payload = build_flights_payload([f for p in parts for f in p[0]], source, req, min(times) if times else None)
    payload["group"] = True
    payload["missing_pairs"] = [f"{x}→{y}" for x, y in still]
    return payload


# ---------------------------------------------------------------------------
# Hoteis
# ---------------------------------------------------------------------------
def sized(url: Optional[str], w: int, h: int) -> Optional[str]:
    """Redimensiona URLs do googleusercontent (parametros apos o ultimo '=')."""
    if not url:
        return None
    if "googleusercontent.com" in url and "=" in url.rsplit("/", 1)[-1]:
        return url.rsplit("=", 1)[0] + f"=w{w}-h{h}-n-k-no"
    return url


def num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def hotel_price(price: Optional[dict], stay_ci: str, stay_co: str, nights: int, adults: int) -> Optional[dict]:
    """Preco do hotel.

    IMPORTANTE: `price.total.amount` da API vem com erro de interpretacao do
    formato brasileiro ("R$ 3.276" -> 3.276). Por isso o total usa
    `total_with_taxes_and_fees`, e a diaria usa `nightly.amount`. O valor e o
    preco do QUARTO para o periodo e `adults` hospedes (nao multiplicar).
    """
    if not isinstance(price, dict):
        return None
    total = num(price.get("total_with_taxes_and_fees"))
    nightly = num((price.get("nightly") or {}).get("amount"))
    if total is None and nightly is None:
        return None
    return {
        "currency": price.get("currency"),
        "nightly": nightly, "total": total,
        "base": num(price.get("base_price")), "taxes": num(price.get("taxes")), "fees": num(price.get("fees")),
        "nights": nights, "adults": adults,
        "window": {"check_in": price.get("check_in"), "check_out": price.get("check_out")},
        "dates_match": price.get("check_in") == stay_ci and price.get("check_out") == stay_co,
        "scope": "quarto para o período e a quantidade de adultos pesquisada",
    }


def amenities_pt(items: list) -> list[str]:
    out = []
    for a in items or []:
        if a.get("is_available", True) and a.get("name"):
            out.append(AMENITY_PT.get(a["name"], a["name"]))
    return list(dict.fromkeys(out))


def nearby_pt(items: list, limit: int) -> list[dict]:
    kinds = {"top_sight": "Atração", "transit": "Transporte", "airport": "Aeroporto", "restaurant": "Restaurante"}
    out = []
    for n in (items or [])[:limit]:
        tt = (n.get("travel_times") or [{}])[0]
        out.append({"name": n.get("name"), "kind": kinds.get(n.get("kind"), "Local"),
                    "time": tt.get("duration"), "mode": MODE_PT.get(tt.get("mode"), tt.get("mode"))})
    return out


def normalize_hotel(h: dict, stay: dict) -> dict:
    loc = h.get("location") or {}
    nearby = nearby_pt(h.get("nearby"), 1)
    location = loc.get("address") or loc.get("neighborhood")
    if not location and nearby:
        n = nearby[0]
        location = f"{n['time']} {n['mode']} de {n['name']}" if n.get("time") else n["name"]
    images = [sized(i.get("link"), 800, 520) for i in (h.get("images") or []) if i.get("link")]
    thumb = sized(h.get("thumbnail"), 640, 420) or (images[0] if images else None)
    stars = h.get("hotel_class") if isinstance(h.get("hotel_class"), int) else None
    return {
        "id": h.get("id"), "name": h.get("name"),
        "type": "Hospedagem por temporada" if h.get("property_type") == "vacation_rental" else "Hotel",
        "stars": stars, "stars_label": h.get("hotel_class_label"),
        "rating": num(h.get("rating")), "reviews_count": h.get("reviews_count"),
        "thumbnail": thumb, "images": images[:6],
        "description": (h.get("description") or "")[:240] or None,
        "location": location, "latitude": loc.get("latitude"), "longitude": loc.get("longitude"),
        "amenities": amenities_pt(h.get("amenities")),
        "price": hotel_price(h.get("price"), stay["check_in"], stay["check_out"], stay["nights"], stay["adults"]),
        "check_in_time": h.get("check_in_time"), "check_out_time": h.get("check_out_time"),
    }


def build_hotels_payload(raw: Any, source: str, req: dict) -> dict:
    if not isinstance(raw, dict) or not isinstance(raw.get("results"), list):
        raise ApiError(502, "bad_response", "Formato inesperado na resposta do serviço de hotéis.")
    stay = {"check_in": req["check_in"], "check_out": req["check_out"], "nights": req["nights"], "adults": req["adults"]}
    hotels = [normalize_hotel(h, stay) for h in raw["results"]]
    return {**base_meta(source), "request": req, "place": (raw.get("place") or {}).get("name"),
            "count": len(hotels), "total_found": raw.get("count"), "page": raw.get("current_page"),
            "total_pages": raw.get("total_pages"), "is_single_hotel": raw.get("is_single_hotel"),
            "currency": req["currency"], "hotels": hotels}


HOTEL_WORDS = re.compile(r"hot[eé]|hotel|pousada|resort|hostel|flat|inn|suite|lodge|apart", re.I)


def build_query(text: str) -> str:
    """Cidade -> 'hotels in <cidade>'; nome de hotel/pousada vai como foi digitado."""
    t = " ".join((text or "").split())
    if not t or len(t) > 100:
        raise ApiError(422, "invalid_params", "Informe a cidade ou o nome do hotel (até 100 caracteres).", "query")
    if HOTEL_WORDS.search(t) or len(t.split()) > 3:
        return t
    return f"hotels in {t}"


@app.get("/api/hotels")
async def api_hotels(request: Request, query: str, check_in: str, check_out: str, adults: int = 1,
                     currency: str = DEFAULT_CURRENCY, page: int = 1, demo: bool = False):
    ci, co, nights = v_stay(check_in, check_out)
    n, cur = v_adults(adults), v_currency(currency)
    if not 1 <= page <= 50:
        raise ApiError(422, "invalid_params", "Página inválida.", "page")
    q = build_query(query)
    req = {"query": query.strip(), "check_in": ci.isoformat(), "check_out": co.isoformat(), "nights": nights,
           "adults": n, "currency": cur, "page": page}

    if use_demo(demo):
        sc = demo_meta()["scenario"]["hotels"]
        if "recife" not in query.lower() or (req["check_in"], req["check_out"], n) != (sc["check_in"], sc["check_out"], sc["adults"]):
            raise ApiError(404, "no_demo_data", "Sem dados de demonstração para esta pesquisa. " + demo_scenario_text())
        return build_hotels_payload(load_demo("hotels_search_recife.json"), "demo", req)

    raw = await upstream(request, HOTELS_URL, "/hotels/search",
                         {"query": q, "currency": cur, "language": "pt", "country": "BR",
                          "check_in": req["check_in"], "check_out": req["check_out"], "adults": n, "page": page},
                         HOTELS_TIMEOUT, "hospedagens")
    return build_hotels_payload(raw, "live", req)


def _stay_params(check_in: str, check_out: str, adults: int, currency: str):
    ci, co, nights = v_stay(check_in, check_out)
    return ci.isoformat(), co.isoformat(), nights, v_adults(adults), v_currency(currency)


def _demo_hotel(hotel: str) -> None:
    if hotel != load_demo("hotel_details.json").get("id"):
        raise ApiError(404, "no_demo_data", "No modo demonstração, detalhes completos existem apenas para o "
                       "primeiro hotel da pesquisa (Hotel Atlante Plaza).")


@app.get("/api/hotels/details")
async def api_hotel_details(request: Request, hotel: str, check_in: str, check_out: str, adults: int = 1,
                            currency: str = DEFAULT_CURRENCY, demo: bool = False):
    hid = v_hotel_id(hotel)
    ci, co, nights, n, cur = _stay_params(check_in, check_out, adults, currency)
    source = "demo" if use_demo(demo) else "live"
    if source == "demo":
        _demo_hotel(hid)
        raw = load_demo("hotel_details.json")
    else:
        raw = await upstream(request, HOTELS_URL, "/hotels/details",
                             {"hotel": hid, "check_in": ci, "check_out": co, "adults": n, "currency": cur,
                              "language": "pt", "country": "BR"}, HOTELS_TIMEOUT, "hospedagens")
    if not isinstance(raw, dict):
        raise ApiError(502, "bad_response", "Formato inesperado nos detalhes do hotel.")
    loc = raw.get("location") or {}
    rv = raw.get("reviews") or {}
    am = amenities_pt(raw.get("amenities")) or None
    for grp in raw.get("amenity_groups") or []:
        am = list(dict.fromkeys((am or []) + amenities_pt(grp.get("items") or grp.get("amenities") or [])))
    paragraphs = raw.get("description_paragraphs") or ([raw["description"]] if raw.get("description") else [])
    return {**base_meta(source), "hotel": {
        "id": raw.get("id"), "name": raw.get("name"), "stars": raw.get("hotel_class") if isinstance(raw.get("hotel_class"), int) else None,
        "stars_label": raw.get("hotel_class_label"), "rating": num(raw.get("rating")),
        "reviews_count": raw.get("reviews_count"), "description": paragraphs,
        "address": loc.get("address"), "neighborhood": loc.get("neighborhood"),
        "neighborhood_description": loc.get("neighborhood_description"), "maps_link": loc.get("maps_link"),
        "phone": (raw.get("contact") or {}).get("phone"), "website": (raw.get("contact") or {}).get("website"),
        "check_in_time": raw.get("check_in_time"), "check_out_time": raw.get("check_out_time"),
        "amenities": am or [], "nearby": nearby_pt(raw.get("nearby"), 10),
        "images": [sized(i.get("link"), 900, 600) for i in raw.get("images") or [] if i.get("link")],
        "rating_histogram": rv.get("histogram") or [],
        "review_topics": [{"name": TOPIC_PT.get(t.get("name"), t.get("name")), "mentions": t.get("mentions"),
                           "positive": t.get("positive"), "negative": t.get("negative")}
                          for t in (rv.get("topics") or [])[:8]],
        "source_ratings": [{"name": s.get("name"), "rating": s.get("rating"), "max": s.get("rating_max"),
                            "reviews_count": s.get("reviews_count")} for s in rv.get("source_ratings") or []],
    }}


@app.get("/api/hotels/prices")
async def api_hotel_prices(request: Request, hotel: str, check_in: str, check_out: str, adults: int = 1,
                           currency: str = DEFAULT_CURRENCY, demo: bool = False):
    hid = v_hotel_id(hotel)
    ci, co, nights, n, cur = _stay_params(check_in, check_out, adults, currency)
    source = "demo" if use_demo(demo) else "live"
    if source == "demo":
        _demo_hotel(hid)
        raw = load_demo("hotel_prices.json")
    else:
        raw = await upstream(request, HOTELS_URL, "/hotels/prices",
                             {"hotel": hid, "check_in": ci, "check_out": co, "adults": n, "currency": cur,
                              "language": "pt", "country": "BR"}, HOTELS_TIMEOUT, "hospedagens")
    if not isinstance(raw, dict):
        raise ApiError(502, "bad_response", "Formato inesperado nos preços do hotel.")
    summary = hotel_price(raw.get("price"), ci, co, nights, n)
    # As tarifas por fornecedor se referem ao periodo de `price` (pode diferir do pesquisado).
    window = (summary or {}).get("window") or {}
    offers = []
    for o in raw.get("offers") or []:
        offers.append({"vendor": o.get("vendor"), "official": bool(o.get("is_official_site")),
                       "nightly": num((o.get("nightly_price") or {}).get("amount")),
                       "total": num((o.get("total_price") or {}).get("amount"))})
    offers.sort(key=lambda o: (o["total"] is None, o["total"] or 0))
    nights_win = None
    try:
        if window.get("check_in") and window.get("check_out"):
            nights_win = (date.fromisoformat(window["check_out"]) - date.fromisoformat(window["check_in"])).days
    except ValueError:
        pass
    return {**base_meta(source), "id": raw.get("id"), "name": raw.get("name"),
            "requested": {"check_in": ci, "check_out": co, "nights": nights, "adults": n},
            "offers_window": {**window, "nights": nights_win},
            "dates_match": bool(summary and summary["dates_match"]),
            "taxes": (summary or {}).get("taxes"), "fees": (summary or {}).get("fees"),
            "currency": cur, "offers": offers}


def _collect_urls(o: Any, out: list) -> None:
    if isinstance(o, str):
        if o.startswith("http") and re.search(r"googleusercontent|ggpht|gstatic|\.(jpe?g|png|webp)(\?|$)", o):
            out.append(o)
    elif isinstance(o, list):
        for x in o:
            _collect_urls(x, out)
    elif isinstance(o, dict):
        for v in o.values():
            _collect_urls(v, out)


@app.get("/api/hotels/photos")
async def api_hotel_photos(request: Request, hotel: str, demo: bool = False):
    hid = v_hotel_id(hotel)
    source = "demo" if use_demo(demo) else "live"
    if source == "demo":
        _demo_hotel(hid)
        details = load_demo("hotel_details.json")
        raw = {"categories": details.get("photo_categories"), "images": details.get("images")}
    else:
        raw = await upstream(request, HOTELS_URL, "/hotels/photos",
                             {"hotel": hid, "language": "pt", "country": "BR"}, HOTELS_TIMEOUT, "hospedagens")
    # Estrutura de /hotels/photos ainda nao confirmada com resposta real: extracao tolerante de URLs.
    urls: list[str] = []
    _collect_urls(raw, urls)
    seen, photos = set(), []
    for u in urls:
        key = u.rsplit("=", 1)[0]
        if key not in seen:
            seen.add(key)
            photos.append({"url": sized(u, 1000, 700), "thumb": sized(u, 320, 220)})
    return {**base_meta(source), "count": len(photos), "photos": photos[:40]}


# ---------------------------------------------------------------------------
# Utilitarios
# ---------------------------------------------------------------------------
async def _probe(client: httpx.AsyncClient, url: str) -> bool:
    try:
        await client.get(url, timeout=2.5)
        return True
    except httpx.HTTPError:
        return False


@app.get("/api/health")
async def api_health(request: Request):
    client = request.app.state.http
    flights, hotels = await asyncio.gather(_probe(client, FLIGHTS_URL + "/"), _probe(client, HOTELS_URL + "/health"))
    return {"status": "ok", "services": {"flights": {"url": FLIGHTS_URL, "up": flights},
                                         "hotels": {"url": HOTELS_URL, "up": hotels}},
            "demo_available": DEMO_DIR.exists(), "demo_forced": DEMO_FORCED}


@app.get("/api/config")
async def api_config():
    sc = demo_meta() if (DEMO_DIR / "meta.json").exists() else None
    return {"agency": AGENCY_NAME, "whatsapp_number": WHATSAPP_NUMBER or None, "demo_forced": DEMO_FORCED,
            "demo_scenario": sc["scenario"] if sc else None, "demo_queried_at": sc["queried_at"] if sc else None}


# ---------------------------------------------------------------------------
# Coletor (job agendado em outro computador) e painel de rotas
# ---------------------------------------------------------------------------
def _auth(secret: str, given: Optional[str], name: str) -> None:
    if not secret:
        raise ApiError(503, "not_configured", f"{name} não está configurado no servidor.")
    if not given or not hmac.compare_digest(secret.encode(), given.encode()):
        raise ApiError(401, "unauthorized", "Acesso não autorizado.")


def _clean_routes(items: Any) -> list[dict]:
    if not isinstance(items, list) or len(items) > 50:
        raise ApiError(422, "invalid_params", "Lista de rotas inválida (máximo de 50 rotas).")
    out, seen = [], set()
    for it in items:
        o, d = v_iata(str((it or {}).get("origin", "")), "origin"), v_iata(str((it or {}).get("destination", "")), "destination")
        if o == d:
            raise ApiError(422, "invalid_params", f"Origem e destino iguais em {o}.")
        n = v_adults(int((it or {}).get("adults", 1)))
        both = bool((it or {}).get("both_ways", False))
        key = (o, d, n)
        if key in seen:
            continue
        seen.add(key)
        out.append({"id": f"{o}-{d}-{n}", "origin": o, "destination": d, "adults": n, "both_ways": both})
    return out


@app.get("/api/collector/config")
async def collector_config(x_ingest_token: Optional[str] = Header(None)):
    _auth(INGEST_TOKEN, x_ingest_token, "INGEST_TOKEN")
    return {"ok": True, **store.get_config(), "groups": GROUPS}


@app.post("/api/collector/ingest")
async def collector_ingest(request: Request, x_ingest_token: Optional[str] = Header(None)):
    _auth(INGEST_TOKEN, x_ingest_token, "INGEST_TOKEN")
    body = await request.json()
    o, d = v_iata(str(body.get("origin", "")), "origin"), v_iata(str(body.get("destination", "")), "destination")
    day = v_date(str(body.get("date", "")), "date")
    n = v_adults(int(body.get("adults", 1)))
    raw = body.get("raw")
    if not isinstance(raw, list) or not raw:
        raise ApiError(422, "invalid_params", "O campo 'raw' deve ser uma lista não vazia de voos.")
    store.put_flights(o, d, day.isoformat(), n, raw)
    return {"ok": True}


@app.post("/api/collector/status")
async def collector_status(request: Request, x_ingest_token: Optional[str] = Header(None)):
    _auth(INGEST_TOKEN, x_ingest_token, "INGEST_TOKEN")
    body = await request.json()
    keys = ("last_run_at", "running", "done", "total", "ok", "failed", "message")
    store.set_status({k: body[k] for k in keys if k in body})
    return {"ok": True}


@app.get("/api/admin/config")
async def admin_get(x_admin_key: Optional[str] = Header(None)):
    _auth(ADMIN_PASSWORD, x_admin_key, "ADMIN_PASSWORD")
    return {"ok": True, **store.get_config(), "groups": GROUPS, "cache": store.cache_stats()}


@app.put("/api/admin/config")
async def admin_put(request: Request, x_admin_key: Optional[str] = Header(None)):
    _auth(ADMIN_PASSWORD, x_admin_key, "ADMIN_PASSWORD")
    body = await request.json()
    st = body.get("settings") or {}
    raw_hours = st.get("hours", [st.get("hour", 3)])
    try:
        hours = sorted({int(h) for h in raw_hours})
        freq, window = int(st.get("frequency_days", 1)), int(st.get("window_days", 30))
    except (TypeError, ValueError):
        raise ApiError(422, "invalid_params", "Valores de configuração inválidos.")
    if freq not in store.FREQUENCIES or not 1 <= len(hours) <= 6 or any(not 0 <= h <= 23 for h in hours) or not 7 <= window <= 60:
        raise ApiError(422, "invalid_params", "Frequência (1, 3 ou 7 dias), horários (de 1 a 6, entre 0 e 23) ou janela (7-60 dias) inválidos.")
    cfg = store.update_config({"frequency_days": freq, "hours": hours, "window_days": window}, _clean_routes(body.get("routes")))
    return {"ok": True, **cfg, "cache": store.cache_stats()}


@app.post("/api/admin/run-now")
async def admin_run_now(x_admin_key: Optional[str] = Header(None)):
    _auth(ADMIN_PASSWORD, x_admin_key, "ADMIN_PASSWORD")
    store.request_run_now()
    return {"ok": True}


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
async def api_not_found(rest: str):
    raise ApiError(404, "not_found", "Endpoint não encontrado.")


# Frontend estatico (deve ser montado por ultimo)
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
