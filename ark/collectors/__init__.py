"""Registro de recolectores: cada tipo de evidencia tiene una función que la convierte en eventos."""
from collections.abc import Callable

from ark.core.event_model import Evento
from ark.core.normalization import Ocultador

from . import burp_import, http, linux, network

Lector = Callable[[bytes, str, Ocultador], list[Evento]]
TIPOS: dict[str, tuple[str, Lector]] = {
    "har": ("Tráfico del navegador (HAR)", http.leer_har),
    "burp": ("Historial de Burp Suite (XML)", burp_import.leer_burp),
    "servidor": ("Registro de la aplicación (JSON por línea)", http.leer_servidor),
    "acceso": ("Registro de acceso de Nginx o Apache", http.leer_acceso),
    "pcap": ("Captura de red (PCAP)", network.leer_pcap),
    "zeek": ("Conexiones de Zeek (conn.log en JSON)", network.leer_zeek),
    "sensor": ("Sensor de procesos del laboratorio", linux.leer_sensor),
    "auditd": ("Auditoría de Linux (audit.log)", linux.leer_auditd),
    "linux": ("Fotografía de configuración de Linux", linux.leer_foto),
}


def adivinar(nombre: str, inicio: bytes) -> str | None:
    """Reconoce el tipo por el contenido y, si no basta, por el nombre."""
    nombre = nombre.lower()
    if inicio[:4] in (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x4d\x3c\xb2\xa1", b"\x0a\x0d\x0d\x0a"):
        return "pcap"
    pistas = ((b"<items", "burp"), (b"msg=audit(", "auditd"), (b'"id.orig_h"', "zeek"), (b'"fotografia"', "linux"),
              (b'"startedDateTime"', "har"), (b'"proceso.inicio"', "sensor"), (b'"archivo.escritura"', "sensor"),
              (b'"http.servidor"', "servidor"), (b'"sesion.abierta"', "servidor"), (b'HTTP/1.', "acceso"))
    for pista, tipo in pistas:
        if pista in inicio:
            return tipo
    return "har" if nombre.endswith(".har") else None
