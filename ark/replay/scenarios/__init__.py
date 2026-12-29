"""Escenarios: cada JSON describe un incidente paso a paso, sin decir cuál es la causa."""
import json
from pathlib import Path

CARPETA = Path(__file__).parent


def lista() -> list[dict]:
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(CARPETA.glob("*.json"))]


def cargar(nombre: str) -> dict:
    """Busca por id dentro de la lista: el nombre nunca se usa para armar una ruta de archivo."""
    for escenario in lista():
        if escenario["id"] == nombre:
            return escenario
    raise KeyError(f"No existe el escenario {nombre!r}. Hay: {', '.join(e['id'] for e in lista())}")
