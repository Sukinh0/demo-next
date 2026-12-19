"""Grupos de aeroportos por cidade. Devem coincidir com frontend/js/airports.js."""
from __future__ import annotations

GROUPS: dict[str, list[str]] = {
    "SAO": ["GRU", "CGH", "VCP"],
    "RIO": ["GIG", "SDU"],
    "BUE": ["EZE", "AEP"],
    "NYC": ["JFK", "EWR", "LGA"],
    "PAR": ["CDG", "ORY"],
    "LON": ["LHR", "LGW"],
}


def expand(code: str) -> list[str]:
    """Um grupo vira a lista de seus aeroportos; um aeroporto continua sendo ele mesmo."""
    return list(GROUPS.get(code, [code]))


def pairs(origin: str, destination: str) -> list[tuple[str, str]]:
    return [(a, b) for a in expand(origin) for b in expand(destination) if a != b]
