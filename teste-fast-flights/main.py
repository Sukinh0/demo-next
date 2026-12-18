import json
import logging
import os
import random
import threading
import time
import traceback

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from primp import Client
from selectolax.lexbor import LexborHTMLParser

from fast_flights import (
    FlightQuery,
    FlightsNotFound,
    Passengers,
    create_query,
    fetch_flights_html,
)
from fast_flights.fetcher import URL as FLIGHTS_URL
from fast_flights import parser as ff_parser

log = logging.getLogger("flights")

app = FastAPI(title="NextDestinos - Flights API")

# --- Educacao com o Google -------------------------------------------------
# Em servidor (IP de datacenter) o Google limita consultas em rajada e responde
# paginas sem dados. Entao: uma consulta por vez, intervalo minimo entre elas,
# espera crescente entre tentativas e cache curto dos resultados.
PROXY = os.getenv("FLIGHTS_PROXY") or None        # opcional: http://usuario:senha@host:porta
CACHE_TTL = int(os.getenv("FLIGHTS_CACHE_TTL", "1800"))   # segundos
MIN_GAP = float(os.getenv("FLIGHTS_MIN_GAP", "2.0"))      # segundos entre consultas ao Google
MAX_ATTEMPTS = int(os.getenv("FLIGHTS_ATTEMPTS", "6"))
_lock = threading.Lock()
_last_call = 0.0
_cache = {}  # chave -> (expira_em, resultado)


# Cookies de consentimento: sem eles, a partir de IPs de servidor o Google pode
# devolver a pagina de consentimento (sem dados de voos).
CONSENT_COOKIE = "SOCS=CAESEwgDEgk0ODE3Nzk3MjQaAmVuIAEaBgiA_LyaBg; CONSENT=YES+cb"


def _diagnose(html):
    low = html.lower()
    title = LexborHTMLParser(html).css_first("title")
    return "len=%d title=%r consent=%s unusual=%s captcha=%s" % (
        len(html), (title.text()[:60] if title else None),
        "consent" in low, "unusual traffic" in low, "captcha" in low or "recaptcha" in low)


def _fetch_with_gap(query):
    global _last_call
    wait = MIN_GAP - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    try:
        client = Client(impersonate="chrome_145", impersonate_os="macos", referer=True,
                        proxy=PROXY, cookie_store=True)
        res = client.get(FLIGHTS_URL, params=query.params(), headers={"Cookie": CONSENT_COOKIE})
        html = res.text
        if "ds:1" not in html:
            log.warning("Google sem ds:1 (HTTP %s): %s", getattr(res, "status_code", "?"), _diagnose(html))
        return html
    finally:
        _last_call = time.time()


def parse_all_flights(html: str):
    """Como fast_flights.parse(), mas inclui os 'Principais voos' (payload[2]).

    A biblioteca le apenas 'Outros voos' (payload[3][0]) e descarta os
    'Principais voos' (payload[2][0]), que costumam ser os mais baratos.
    Aqui juntamos os dois grupos e reaproveitamos o parser original.
    """
    script = LexborHTMLParser(html).css_first(r"script.ds\:1")
    if script is None:
        raise FlightsNotFound("resposta do Google sem dados de voos (script ds:1 ausente)")

    js = script.text()
    data = js.split("data:", 1)[1].rsplit(",", 1)[0]
    if data.endswith("errorHasStatus: true"):
        raise FlightsNotFound("no flights found; received error")

    payload = json.loads(data)
    if not isinstance(payload, list) or len(payload) < 4:
        # Resposta degenerada (sem blocos de voos): tratar como "sem dados" para repetir a consulta.
        raise FlightsNotFound("resposta do Google sem blocos de voos")

    best = []
    if len(payload) > 2 and payload[2] and payload[2][0]:
        best = payload[2][0]

    other = []
    if len(payload) > 3 and payload[3] and payload[3][0]:
        other = payload[3][0]

    merged, seen = [], set()
    for item in [*best, *other]:
        key = json.dumps(item[0][2], sort_keys=True)  # trechos (horarios/aeroportos)
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)

    if len(payload) > 3 and payload[3]:
        payload[3][0] = merged or None
    else:
        payload[3:4] = [[merged or None]]

    # Em alguns IPs/regioes o Google omite os metadados de companhias/aliancas
    # (payload[7][1]); a biblioteca quebra com IndexError. Os voos nao dependem deles.
    try:
        _ = payload[7][1][0], payload[7][1][1]
    except (IndexError, TypeError):
        while len(payload) < 8:
            payload.append(None)
        payload[7] = [None, [[], []]]

    return ff_parser.parse_js("data:" + json.dumps(payload) + ",0")


@app.get("/")
def home():
    return {"status": "API de voos funcionando", "inclui_principais_voos": True}


@app.get("/flights")
def search_flights(
    origin: str,
    destination: str,
    date: str,
    adults: int = 1,
    currency: str = "BRL"
):
    try:
        query = create_query(
            flights=[
                FlightQuery(
                    date=date,
                    from_airport=origin.upper(),
                    to_airport=destination.upper()
                )
            ],
            seat="economy",
            trip="one-way",
            passengers=Passengers(adults=adults),
            currency=currency
        )

        # Cache: repetir a mesma pesquisa nao volta a bater no Google.
        key = (origin.upper(), destination.upper(), date, adults, currency)
        hit = _cache.get(key)
        if hit and hit[0] > time.time():
            return jsonable_encoder(hit[1])

        # O Google responde de vez em quando com "sem dados" (instabilidade/limite):
        # tenta de novo, com espera crescente, antes de desistir.
        result = None
        last_error = None
        with _lock:
            hit = _cache.get(key)  # outra requisicao pode ter preenchido enquanto esperavamos
            if hit and hit[0] > time.time():
                return jsonable_encoder(hit[1])
            for attempt in range(MAX_ATTEMPTS):
                try:
                    html = _fetch_with_gap(query)
                    result = parse_all_flights(html)
                    break
                except FlightsNotFound as exc:
                    last_error = exc
                    log.warning("Tentativa %d sem dados do Google: %s", attempt + 1, exc)
                    time.sleep(1.0 * (attempt + 1) + random.random())
        if result is None:
            return JSONResponse(
                status_code=404,
                content={"error": "not_found", "detail": str(last_error)},
            )
        _cache[key] = (time.time() + CACHE_TTL, jsonable_encoder(result))
        return jsonable_encoder(result)
    except Exception as exc:  # mostra a causa real em vez de "Internal Server Error"
        log.error("Falha na busca de voos:\n%s", traceback.format_exc())
        return JSONResponse(
            status_code=500,
            content={"error": type(exc).__name__, "detail": str(exc)[:500]},
        )
