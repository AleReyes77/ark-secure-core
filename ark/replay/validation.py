"""El experimento: repite el incidente muchas veces, cambia una sola cosa por vez y compara."""
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from ark.analyzers import analizar
from ark.collectors import TIPOS
from ark.core.causal_engine import EVITA, fisher, formular, veredicto
from ark.core.event_model import Evento, huella
from ark.core.normalization import Ocultador

from .snapshots import aislamiento, ejecutar, estado_inicial

PARALELOS = 6


@dataclass(slots=True)
class Ensayo:
    aciertos: int
    total: int
    firmas: list[Counter]


def observar(evidencias: dict[str, bytes]) -> list[Evento]:
    """Lee las evidencias de una celda con los mismos recolectores que usa una investigación real."""
    ocultador = Ocultador("ensayo")
    return [e for tipo, contenido in evidencias.items() for e in TIPOS[tipo][1](contenido, huella(contenido), ocultador)]


def intervenir(pasos: list[dict], cambio: dict) -> list[dict]:
    """Devuelve los pasos con un solo cambio: quitar, insertar o modificar.

    Lo que se quita deja una pausa en su lugar, como un placebo: así el ensayo no dura menos que el original.
    """
    if "omitir" in cambio:
        return [{"id": p["id"], "pausa": True} if p["id"] in cambio["omitir"] else p for p in pasos]
    if "antes_de" in cambio:
        i = next(i for i, p in enumerate(pasos) if p["id"] == cambio["antes_de"])
        return [*pasos[:i], cambio["insertar"], *pasos[i:]]
    return [{**p, **cambio.get("cambiar", {}).get(p["id"], {})} for p in pasos]


class Experimento:
    def __init__(self, escenario: dict, veces: int = 5, publicos: list[str] | None = None):
        self.esc, self.veces, self.alcance = escenario, veces, {"publicos": publicos or []}
        self.celdas = 0

    def _un_ensayo(self, pasos: list[dict], variante: str) -> tuple[bool, Counter]:
        eventos = observar(ejecutar(pasos, variante))
        ocurrio = any(h.regla == self.esc["regla"] for h in analizar(eventos, self.alcance))
        return ocurrio, Counter(e.firma for e in eventos)

    def _repetir(self, planes: list[tuple[list[dict], str]]) -> list[Ensayo]:
        """Lanza todas las repeticiones de todos los planes a la vez, seis celdas como máximo."""
        trabajos = [plan for plan in planes for _ in range(self.veces)]
        self.celdas += len(trabajos)
        with ThreadPoolExecutor(PARALELOS) as grupo:
            salidas = list(grupo.map(lambda t: self._un_ensayo(*t), trabajos))
        tandas = [salidas[i:i + self.veces] for i in range(0, len(salidas), self.veces)]
        return [Ensayo(sum(ok for ok, _ in t), len(t), [f for _, f in t]) for t in tandas]

    def _ocurre(self, *listas: list[dict]) -> list[bool]:
        return [e.aciertos == e.total for e in self._repetir([(x, "vulnerable") for x in listas])]

    def _minima(self, pasos: list[dict], filas: dict[str, dict]) -> list[str]:
        """Busca la secuencia más corta que todavía provoca el efecto y descubre pasos que se suplen entre sí."""
        utiles = [p for p in pasos if filas[p["id"]]["veredicto"] != "irrelevante"]
        if self._ocurre(utiles)[0]:
            return [p["id"] for p in utiles]
        quedan = list(pasos)
        for p in pasos:
            if filas[p["id"]]["veredicto"] == "irrelevante":
                sin = [q for q in quedan if q is not p]
                if self._ocurre(sin)[0]:
                    quedan = sin
        suplentes = [p for p in quedan if filas[p["id"]]["veredicto"] == "irrelevante"]
        fuera = [p for p in pasos if p not in quedan]
        for s in suplentes:
            filas[s["id"]]["veredicto"] = "redundante"
            cambios = [[p for p in pasos if p is f or (p in quedan and p is not s)] for f in fuera]
            for f, sirve in zip(fuera, self._ocurre(*cambios) if cambios else [], strict=True):
                if sirve:
                    filas[f["id"]]["veredicto"] = "redundante"
        return [p["id"] for p in quedan]

    def _correccion(self, filas: list[dict]) -> dict | None:
        """La corrección sirve si elimina el efecto y si lo que debía funcionar sigue funcionando."""
        arreglo = next((f for f in filas if f["id"] == "corregir"), None)
        if not arreglo:
            return None
        pasos = self.esc.get("funcional", [])
        estados = {e.datos["peticion"]: e.datos["estado"] for e in observar(ejecutar(pasos, "corregida")) if e.tipo == "http.cliente"}
        fallas = [p["texto"] for p in pasos if estados.get(f"ark-{p['id']}") != p["espera"]]
        return {"elimina": arreglo["veredicto"] == EVITA, "conserva": not fallas if pasos else None,
                "fallas": fallas, "comprobados": len(pasos)}

    def correr(self) -> dict:
        inicio, pasos = time.time(), self.esc["pasos"]
        extra = self.esc.get("intervenciones", [])
        hipotesis = formular(pasos, extra)
        planes = [(pasos, "vulnerable")] + [(intervenir(pasos, {"omitir": [p["id"]]}), "vulnerable") for p in pasos]
        planes += [(intervenir(pasos, i), i.get("variante", "vulnerable")) for i in extra]
        base, *ensayos = self._repetir(planes)
        filas = [{**h, "aciertos": e.aciertos, "total": e.total, "firmas": e.firmas,
                  "p": round(fisher(base.aciertos, base.total, e.aciertos, e.total), 4),
                  "veredicto": veredicto(base.aciertos, base.total, e.aciertos, e.total, h["paso"] is None)}
                 for h, e in zip(hipotesis, ensayos, strict=True)]
        reproducido = base.aciertos == base.total
        minima = self._minima(pasos, {f["paso"]: f for f in filas if f["paso"]}) if reproducido else []
        causas = [f for f in filas if f["paso"] and f["veredicto"] in ("necesaria", "redundante")]
        estado = "confirmado en laboratorio" if causas else "sin causa demostrada" if reproducido else "no reproducido"
        return {"escenario": self.esc["id"], "titulo": self.esc["titulo"], "pregunta": self.esc["pregunta"], "regla": self.esc["regla"],
                "estado": estado, "veces": self.veces, "pasos": pasos, "minima": minima, "intervenciones": filas,
                "base": {"aciertos": base.aciertos, "total": base.total, "firmas": base.firmas},
                "correccion": self._correccion(filas) if reproducido else None, "estado_inicial": estado_inicial(),
                "aislamiento": aislamiento(), "celdas": self.celdas, "segundos": round(time.time() - inicio, 1)}


def prueba_de_regresion(experimento: dict) -> str:
    """Escribe un archivo de pytest que falla mientras el problema exista y pasa cuando se corrige."""
    pasos = [p for p in experimento["pasos"] if p["id"] in experimento["minima"]]
    cuerpo = ",\n".join(f"    {p!r}" for p in pasos)
    return f'''"""Prueba generada por Ark a partir del experimento «{experimento["escenario"]}».

{experimento["titulo"]}. Usa la secuencia mínima: {len(pasos)} de {len(experimento["pasos"])} pasos.
ARK_VARIANTE=vulnerable la hace fallar; sin esa variable prueba la versión corregida.
"""
import os

from ark.analyzers import analizar
from ark.replay.snapshots import ejecutar
from ark.replay.validation import observar

PASOS = [
{cuerpo},
]


def test_{experimento["escenario"].replace("-", "_")}_no_vuelve():
    eventos = observar(ejecutar(PASOS, os.environ.get("ARK_VARIANTE", "corregida")))
    reglas = {{h.regla for h in analizar(eventos, {{"publicos": []}})}}
    assert "{experimento["regla"]}" not in reglas
'''
