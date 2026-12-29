"""Sensor de procesos: observa la aplicación desde el intérprete de Python, sin que ella lo sepa.

Uso: python sensor.py app.py
"""
import json
import os
import runpy
import sys
import threading
import time

CELDA = os.environ["ARK_CELDA"]
SALIDA = os.open(os.path.join(CELDA, "sistema.jsonl"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
PROPIOS = ("servidor.jsonl", "puerto.txt")


def anotar(tipo: str, **datos) -> None:
    fila = {"tipo": tipo, "ts": time.time(), "pid": os.getpid(), "hilo": threading.get_native_id(), "uid": os.getuid(), **datos}
    os.write(SALIDA, json.dumps(fila).encode() + b"\n")


def vigilar(suceso: str, args: tuple) -> None:
    """Python llama a esta función antes de cada acción delicada (PEP 578). Aquí solo interesan dos."""
    if suceso == "subprocess.Popen":
        programa, argumentos = args[0], args[1]
        anotar("proceso.inicio", programa=os.path.basename(os.fsdecode(programa)),
               argumentos=" ".join(map(str, argumentos[1:])).replace(CELDA, "$CELDA"))
    elif suceso == "open":
        ruta, _, banderas = args
        escribe = banderas & (os.O_WRONLY | os.O_RDWR)
        if escribe and isinstance(ruta, str) and ruta.startswith(CELDA) and not ruta.endswith(PROPIOS):
            anotar("archivo.escritura", ruta=ruta.replace(CELDA, "$CELDA"))


if __name__ == "__main__":
    sys.addaudithook(vigilar)
    runpy.run_path(sys.argv[1], run_name="__main__")
