"""Mide el motor contra escenarios cuya causa se conoce y lo compara con dos métodos más simples."""
import json
import time
from pathlib import Path

from ark.analyzers import analizar
from ark.configuracion import RAIZ
from ark.core.causal_engine import cadena, construir_grafo, faltantes, respaldar
from ark.core.correlation import relacionar
from ark.replay import scenarios
from ark.replay.snapshots import ejecutar
from ark.replay.validation import Experimento, observar

VERDAD = RAIZ / "tests" / "research" / "verdad.json"
ALCANCE = {"publicos": ["/api/documentos/3"]}
QUITAR = {"har": "No hay tráfico del navegador", "servidor": "No hay registro del servidor",
          "sensor": "No hay eventos del sistema operativo"}


def proponer(escenario: dict, evidencias: dict[str, bytes]) -> dict[str, set[str]]:
    """Qué pasos señalaría como causa cada método que no experimenta."""
    eventos = observar(evidencias)
    hallazgos = [h for h in analizar(eventos, ALCANCE) if h.regla == escenario["regla"]]
    if not hallazgos:
        return {"cercania": set(), "datos": set()}
    relaciones = relacionar(eventos)
    grafo = construir_grafo(eventos, relaciones + respaldar(eventos, relaciones, hallazgos), hallazgos)
    pasos = {e.id: e.datos["peticion"].removeprefix("ark-") for e in eventos if e.tipo == "http.cliente"}
    fin = max(e.ts for e in eventos if e.id in hallazgos[0].eventos)
    cerca = {pasos[e.id] for e in eventos if e.id in pasos and fin - 1 <= e.ts <= fin}
    return {"cercania": cerca, "datos": {pasos[n] for n in cadena(grafo, hallazgos[0].id) if n in pasos}}


def causas(experimento: dict) -> set[str]:
    return {i["paso"] for i in experimento["intervenciones"] if i["paso"] and i["veredicto"] in ("necesaria", "redundante")}


def reconoce_huecos(evidencias: dict[str, bytes]) -> list[bool]:
    """Quita una fuente por vez: el motor debe decir que falta esa, y no decirlo cuando está."""
    def temas(e: dict[str, bytes]) -> set[str]:
        eventos = observar(e)
        return {f["tema"] for f in faltantes(eventos, relacionar(eventos), ALCANCE)}
    completas = temas(evidencias)
    return [tema in temas({k: v for k, v in evidencias.items() if k != fuente}) and tema not in completas
            for fuente, tema in QUITAR.items()]


def medir(verdad: Path = VERDAD, veces: int = 5) -> dict:
    reales = json.loads(verdad.read_text(encoding="utf-8"))
    cuenta = {m: {"bien": 0, "de_mas": 0, "omitidos": 0} for m in ("cercania", "datos", "experimento")}
    filas, huecos = [], []
    for escenario in scenarios.lista():
        real = set(reales[escenario["id"]])
        evidencias = ejecutar(escenario["pasos"], con_red=True)
        inicio = time.time()
        primero, segundo = (Experimento(escenario, veces, ALCANCE["publicos"]).correr() for _ in range(2))
        propuestas = {**proponer(escenario, evidencias), "experimento": causas(primero)}
        for metodo, propuesta in propuestas.items():
            cuenta[metodo]["bien"] += len(propuesta & real)
            cuenta[metodo]["de_mas"] += len(propuesta - real)
            cuenta[metodo]["omitidos"] += len(real - propuesta)
        huecos += reconoce_huecos(evidencias)
        iguales = [i["veredicto"] for i in primero["intervenciones"]] == [i["veredicto"] for i in segundo["intervenciones"]]
        filas.append({"escenario": escenario["id"], "reales": sorted(real), "repetible": iguales,
                      "segundos": round((time.time() - inicio) / 2, 1), "celdas": primero["celdas"],
                      **{m: sorted(p) for m, p in propuestas.items()}})
    resumen = {m: {**c, "precision": round(c["bien"] / max(1, c["bien"] + c["de_mas"]), 2),
                   "recall": round(c["bien"] / max(1, c["bien"] + c["omitidos"]), 2)} for m, c in cuenta.items()}
    return {"metodos": resumen, "escenarios": filas, "huecos": [sum(huecos), len(huecos)],
            "repetibles": [sum(f["repetible"] for f in filas), len(filas)]}
