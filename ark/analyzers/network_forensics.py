"""Busca comportamientos raros en la red. Todos son sospechas: el tráfico no dice la intención."""
from collections import Counter, defaultdict
from ipaddress import ip_address
from math import log2
from statistics import mean, pstdev

from ark.core.event_model import Evento, Hallazgo


def entropia(texto: str) -> float:
    """Desorden por letra, en bits: una palabra ronda 3 y un texto cifrado en base32 pasa de 4."""
    return -sum(n / len(texto) * log2(n / len(texto)) for n in Counter(texto).values())


def analizar(orden: list[Evento], alcance: dict) -> list[Hallazgo]:
    por_par, puertos, hallazgos = defaultdict(list), defaultdict(dict), []
    for e in orden:
        d = e.datos
        if e.tipo == "red.dns":
            etiqueta = max(d["nombre"].split("."), key=len)
            if len(etiqueta) >= 32 and entropia(etiqueta) > 3.6:
                hallazgos.append(Hallazgo(
                    "dns-inusual", f"Nombre DNS muy largo desde {d['cliente']}", d["nombre"], [e.id],
                    "Los nombres largos y desordenados a veces esconden datos que salen por DNS.",
                    "Averiguar qué programa hizo la consulta y a quién pertenece el dominio."))
        elif e.tipo == "red.conversacion":
            por_par[d["cliente"], d["servidor"], d["puerto_servidor"]].append(e)
            if not d.get("respondio"):
                puertos[d["cliente"], d["servidor"]].setdefault(d["puerto_servidor"], e)
            if d.get("credencial_visible") and not ip_address(d["servidor"]).is_loopback:
                hallazgos.append(Hallazgo(
                    "credencial-en-claro", f"Una credencial viaja sin cifrar hacia {d['servidor']}",
                    f"{d['cliente']}|{d['servidor']}", [e.id], "La petición lleva cookie o Authorization por HTTP sin TLS.",
                    "Servir la aplicación solo por HTTPS y marcar las cookies como Secure.", "observado"))
    for (cliente, servidor, puerto), vistas in por_par.items():
        pausas = [b.ts - a.ts for a, b in zip(vistas, vistas[1:], strict=False)]
        if len(pausas) >= 6 and mean(pausas) > 1 and pstdev(pausas) / mean(pausas) < 0.1:
            hallazgos.append(Hallazgo(
                "contacto-periodico", f"{cliente} contacta a {servidor} cada {mean(pausas):.0f} s", f"{cliente}|{servidor}|{puerto}",
                [e.id for e in vistas], "Un intervalo tan regular suele ser de un programa, no de una persona.",
                "Identificar el proceso: puede ser una actualización legítima o un programa no deseado."))
    for (cliente, servidor), cerrados in puertos.items():
        if len(cerrados) >= 15:
            hallazgos.append(Hallazgo(
                "barrido-de-puertos", f"{cliente} probó {len(cerrados)} puertos cerrados de {servidor}", f"{cliente}|{servidor}",
                [e.id for e in cerrados.values()][:50], "Muchos intentos sin respuesta a puertos distintos parecen un barrido.",
                "Comprobar si es una revisión autorizada."))
    return hallazgos
