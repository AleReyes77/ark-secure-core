"""Compara lo que ve cada identidad para encontrar accesos a datos de otra persona."""
from collections import defaultdict

from ark.core.event_model import Evento, Hallazgo


def analizar(orden: list[Evento], alcance: dict) -> list[Hallazgo]:
    publicos = alcance.get("publicos")
    pendientes = ["Falta declarar qué recursos son públicos."] if publicos is None else []
    por_recurso: dict[tuple[str, str], list[Evento]] = defaultdict(list)
    hallazgos = []
    for e in orden:
        d = e.datos
        if e.tipo != "http.cliente" or d["estado"] != 200 or d["ruta"] in (publicos or ()):
            continue
        quien, dueno = d.get("identidad"), d.get("dueno")
        if quien and dueno and quien != dueno and quien not in alcance.get("supervisores", ()):
            hallazgos.append(Hallazgo(
                "objeto-ajeno", f"La cuenta {quien} puede leer datos de {dueno}", f"{quien}|{d['metodo']}|{d['ruta']}", [e.id],
                f"{quien} pidió {d['ruta']} y recibió un recurso cuyo propietario es {dueno}.",
                "Comprobar en el servidor que el recurso pertenece a quien lo pide, antes de responder.", faltante=pendientes))
        elif quien and d.get("cuerpo") and d.get("sesion") and not dueno:
            por_recurso[d["ruta"], d["cuerpo"]].append(e)
    for (ruta, _), vistos in por_recurso.items():
        personas = {e.datos["identidad"]: e for e in vistos}
        if len(personas) > 1 and any(c.isdigit() for c in ruta):
            hallazgos.append(Hallazgo(
                "respuesta-identica", f"{len(personas)} identidades reciben lo mismo en {ruta}", ruta,
                [e.id for e in personas.values()], "La respuesta es idéntica y la ruta apunta a un objeto concreto.",
                "Revisar si ese objeto debería ser privado.",
                faltante=[*pendientes, "La respuesta no dice quién es el propietario."]))
    return hallazgos
