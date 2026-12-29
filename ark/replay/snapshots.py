"""Prepara cada celda: una carpeta nueva, el mismo estado inicial y ninguna salida a Internet."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from functools import cache
from pathlib import Path

from ark.configuracion import RAIZ
from ark.core.event_model import huella

ESTADO = RAIZ / "labs" / "web" / "estado.json"
SALIDAS = {"trafico.har": "har", "servidor.jsonl": "servidor", "sistema.jsonl": "sensor", "red.pcap": "pcap"}
CELDA = "/celda"


def _bwrap(carpeta: str) -> list[str]:
    """Orden que encierra un programa: disco de solo lectura, red propia vacía y sin ver otros procesos."""
    base = os.path.realpath(sys.base_prefix)
    extra = [] if base.startswith("/usr") else ["--ro-bind", base, base]
    return ["bwrap", "--unshare-all", "--uid", "0", "--gid", "0", "--cap-add", "CAP_NET_RAW", "--die-with-parent", "--new-session",
            "--clearenv", "--setenv", "PATH", "/usr/bin", "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin",
            "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", *extra, "--proc", "/proc", "--dev", "/dev",
            "--ro-bind", str(RAIZ / "ark" / "replay"), "/ark/ark/replay", "--ro-bind", str(RAIZ / "labs"), "/ark/labs",
            "--bind", carpeta, CELDA]


@cache
def aislamiento() -> str:
    """«celda» si bubblewrap funciona aquí; «proceso» si no, y el informe lo dice."""
    if not shutil.which("bwrap"):
        return "proceso"
    with tempfile.TemporaryDirectory(prefix="ark-") as carpeta:
        prueba = subprocess.run([*_bwrap(carpeta), "/usr/bin/true"], capture_output=True)
    return "celda" if prueba.returncode == 0 else "proceso"


def estado_inicial() -> str:
    """Huella del punto de partida: dos experimentos solo se comparan si coincide."""
    partes = [ESTADO, ESTADO.with_name("app.py"), ESTADO.with_name("sensor.py")]
    return huella(b"".join(p.read_bytes() for p in partes))


def ejecutar(pasos: list[dict], variante: str = "vulnerable", con_red: bool = False) -> dict[str, bytes]:
    """Repite los pasos en una celda nueva y devuelve las evidencias que quedaron, por tipo."""
    encerrada = aislamiento() == "celda"
    with tempfile.TemporaryDirectory(prefix="ark-") as carpeta:
        lugar = Path(carpeta)
        shutil.copy(ESTADO, lugar / "estado.json")
        pedido = {"pasos": pasos, "variante": variante, "con_red": con_red and encerrada}
        (lugar / "pedido.json").write_text(json.dumps(pedido))
        interprete = os.path.realpath(sys.executable)
        if encerrada:
            orden = [*_bwrap(carpeta), interprete, "/ark/ark/replay/cell.py", CELDA]
        else:
            orden = [interprete, str(RAIZ / "ark" / "replay" / "cell.py"), carpeta]
        r = subprocess.run(orden, capture_output=True, text=True, timeout=30)
        if r.returncode:
            raise RuntimeError(f"La celda falló: {r.stderr.strip()[-400:]}")
        return {tipo: (lugar / n).read_bytes() for n, tipo in SALIDAS.items() if (lugar / n).exists()}
