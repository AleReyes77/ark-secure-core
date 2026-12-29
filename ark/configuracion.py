"""Dónde guarda Ark sus datos y con qué límites trabaja."""
import json
import os
import secrets
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = Path(os.environ.get("ARK_DATOS", Path.home() / ".ark-secure-core"))
MAX_EVIDENCIA = 64 * 1024 * 1024
MAX_EVENTOS = 50_000


def base_de_datos() -> str:
    """SQLite si nadie dice otra cosa; PostgreSQL si ARK_DB trae una dirección."""
    return os.environ.get("ARK_DB", f"sqlite:///{DATOS / 'ark.db'}")


def secreto(nombre: str) -> str:
    """Lee un secreto de la carpeta de datos y, si no existe, lo crea al azar."""
    DATOS.mkdir(parents=True, exist_ok=True, mode=0o700)
    archivo = DATOS / "secretos.json"
    todos = json.loads(archivo.read_text()) if archivo.exists() else {}
    if nombre not in todos:
        todos[nombre] = secrets.token_urlsafe(32)
        with os.fdopen(os.open(archivo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(todos, f)
    return todos[nombre]
