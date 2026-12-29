"""Analizadores: cada uno mira los eventos y devuelve sospechas, nunca certezas."""
from ark.core.event_model import Evento, Hallazgo

from . import identity, linux_security, network_forensics, web_security

ANALIZADORES = (web_security.analizar, identity.analizar, network_forensics.analizar, linux_security.analizar)


def analizar(eventos: list[Evento], alcance: dict) -> list[Hallazgo]:
    orden = sorted(eventos, key=lambda e: (e.ts, e.id))
    unicos = {h.id: h for buscar in ANALIZADORES for h in buscar(orden, alcance)}
    return list(unicos.values())
