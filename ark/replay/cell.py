"""Corre DENTRO de la celda: enciende la aplicación, repite los pasos y deja las evidencias en la carpeta.

Solo usa la biblioteca estándar, para que la celda no necesite nada instalado.
Uso: python cell.py /carpeta/de/la/celda
"""
import http.client
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

LABORATORIO = Path(__file__).resolve().parents[2] / "labs" / "web"
PAUSA = 0.004  # Lo que tarda, más o menos, una petición: es el placebo de un paso quitado.
PAQUETE_PROPIO = 4  # En la interfaz local cada paquete se ve dos veces; el tipo 4 es la copia de salida.


def abrir_escucha() -> socket.socket | None:
    """Permiso para ver los paquetes de la celda. Algunos Linux lo niegan con AppArmor: entonces el caso queda sin red y lo dice."""
    try:
        s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(3))
    except PermissionError:
        return None
    s.bind(("lo", 0))
    s.settimeout(0.05)
    return s


def capturar(s: socket.socket, archivo: Path, fin: threading.Event) -> None:
    """Escribe un PCAP con todo lo que pasa por la red interna de la celda."""
    with s, open(archivo, "wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        while not fin.is_set():
            try:
                datos, origen = s.recvfrom(65535)
            except TimeoutError:
                continue
            if origen[2] != PAQUETE_PROPIO:
                ahora = time.time()
                f.write(struct.pack("<IIII", int(ahora), int(ahora % 1 * 1e6), len(datos), len(datos)) + datos)


def esperar_puerto(celda: Path) -> int:
    for _ in range(400):
        archivo = celda / "puerto.txt"
        if archivo.exists() and (texto := archivo.read_text()):
            return int(texto)
        time.sleep(0.01)
    raise TimeoutError("La aplicación del laboratorio no arrancó en 4 segundos.")


def dar_paso(puerto: int, paso: dict, sesiones: dict, clave: str) -> dict:
    """Hace una petición y la anota con el formato HAR que usan los navegadores."""
    quien = paso["identidad"]
    pide = {"X-Request-Id": f"ark-{paso['id']}", "Content-Type": "application/json"}
    galleta = sesiones.get(paso.get("usar_sesion_de") or quien)
    if galleta:
        pide["Cookie"] = f"sesion={galleta}"
    cuerpo = paso.get("cuerpo")
    if paso.get("entrar"):
        cuerpo = {"usuario": quien, "clave": clave}
    inicio = time.time()
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=5)
    c.request(paso["metodo"], paso["ruta"], json.dumps(cuerpo) if cuerpo else None, pide)
    r = c.getresponse()
    texto = r.read().decode()
    duracion = (time.time() - inicio) * 1000
    c.close()
    if nueva := r.getheader("Set-Cookie"):
        valor = nueva.split(";")[0].removeprefix("sesion=")
        sesiones[quien] = valor
        if valor:
            sesiones[paso["id"]] = valor
    lista = [{"name": k, "value": v} for k, v in pide.items()]
    return {"startedDateTime": datetime.fromtimestamp(inicio, UTC).isoformat(), "time": duracion, "_identidad": quien,
            "request": {"method": paso["metodo"], "url": f"http://127.0.0.1:{puerto}{paso['ruta']}", "headers": lista},
            "response": {"status": r.status, "headers": [{"name": k, "value": v} for k, v in r.getheaders()],
                         "content": {"mimeType": "application/json", "text": texto}}}


def main(celda: Path) -> None:
    pedido = json.loads((celda / "pedido.json").read_text())
    clave = json.loads((celda / "estado.json").read_text())["clave"]
    fin, hilo = threading.Event(), None
    if pedido["con_red"] and (escucha := abrir_escucha()):
        hilo = threading.Thread(target=capturar, args=(escucha, celda / "red.pcap", fin))
        hilo.start()
    entorno = {**os.environ, "ARK_CELDA": str(celda), "ARK_CORREGIDA": "1" if pedido["variante"] == "corregida" else "0"}
    aplicacion = subprocess.Popen([sys.executable, LABORATORIO / "sensor.py", LABORATORIO / "app.py"], env=entorno)
    try:
        puerto, sesiones = esperar_puerto(celda), {}
        entradas = []
        for p in pedido["pasos"]:
            if p.get("pausa"):
                time.sleep(PAUSA)
            else:
                entradas.append(dar_paso(puerto, p, sesiones, clave))
        har = {"log": {"version": "1.2", "creator": {"name": "ark", "version": "0.1"}, "entries": entradas}}
        (celda / "trafico.har").write_text(json.dumps(har, ensure_ascii=False))
    finally:
        aplicacion.terminate()
        aplicacion.wait(5)
        fin.set()
        if hilo:
            hilo.join()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
