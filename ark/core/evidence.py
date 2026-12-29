"""La bóveda: guarda cada evidencia original por su huella y encadena todo lo que se hace con ella."""
import json
import os
from pathlib import Path

from .event_model import huella

INICIO = "0" * 64


class EvidenciaAlterada(Exception):
    """El contenido guardado ya no coincide con su huella."""


class Boveda:
    def __init__(self, raiz: Path):
        self.raiz = raiz
        raiz.mkdir(parents=True, exist_ok=True, mode=0o700)

    def _lugar(self, clave: str) -> Path:
        return self.raiz / clave[:2] / clave

    def guardar(self, contenido: bytes) -> str:
        """Escribe primero en un archivo temporal: un corte de luz no deja evidencias a medias."""
        clave = huella(contenido)
        lugar = self._lugar(clave)
        if not lugar.exists():
            lugar.parent.mkdir(exist_ok=True, mode=0o700)
            temporal = lugar.with_suffix(".tmp")
            temporal.write_bytes(contenido)
            os.chmod(temporal, 0o400)
            os.replace(temporal, lugar)
        return clave

    def leer(self, clave: str) -> bytes:
        contenido = self._lugar(clave).read_bytes()
        if huella(contenido) != clave:
            raise EvidenciaAlterada(clave)
        return contenido

    def intacta(self, clave: str) -> bool:
        try:
            self.leer(clave)
            return True
        except (EvidenciaAlterada, OSError):
            return False


def sellar(anterior: str, registro: dict) -> str:
    """Huella de un registro más la del registro anterior: así se forma la cadena."""
    campos = {k: registro[k] for k in ("caso", "ts", "actor", "accion", "detalle")}
    return huella(anterior + json.dumps(campos, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def cadena_rota(registros: list[dict]) -> int | None:
    """Posición del primer registro que no cuadra, o None si toda la cadena está bien."""
    anterior = INICIO
    for i, r in enumerate(registros):
        if r["anterior"] != anterior or sellar(anterior, r) != r["huella"]:
            return i
        anterior = r["huella"]
    return None
