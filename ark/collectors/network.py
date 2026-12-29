"""Lee tráfico de red: arma conversaciones TCP y UDP desde un PCAP, o las toma de Zeek ya armadas."""
import io
import json

from ark.core.event_model import Capa, Evento
from ark.core.normalization import Ocultador, a_epoca

MAX_PAQUETES = 200_000
METODOS = (b"GET ", b"POST ", b"PUT ", b"PATCH ", b"DELETE ", b"HEAD ", b"OPTIONS ")


def nombre_tls(datos: bytes) -> str | None:
    """Saca del saludo TLS el nombre del sitio (SNI), que viaja sin cifrar."""
    try:
        if datos[0] != 0x16 or datos[5] != 0x01:
            return None
        i = 43 + 1 + datos[43]
        i += 2 + int.from_bytes(datos[i:i + 2])
        i += 1 + datos[i]
        fin = i + 2 + int.from_bytes(datos[i:i + 2])
        i += 2
        while i + 4 <= fin:
            tipo, largo = int.from_bytes(datos[i:i + 2]), int.from_bytes(datos[i + 2:i + 4])
            if tipo == 0:
                n = int.from_bytes(datos[i + 7:i + 9])
                return datos[i + 9:i + 9 + n].decode("ascii", "replace")
            i += 4 + largo
    except IndexError:
        pass
    return None


def http_en_claro(datos: bytes, ocultador: Ocultador) -> dict:
    """Primera línea y cabeceras útiles de una petición sin cifrar. Nunca copia credenciales."""
    if not datos.startswith(METODOS):
        return {}
    lineas = datos.split(b"\r\n\r\n")[0].decode("latin-1").split("\r\n")
    metodo, url, *_ = lineas[0].split(" ")
    cab = {k.lower(): v.strip() for k, _, v in (x.partition(":") for x in lineas[1:])}
    return {"metodo": metodo, "ruta": ocultador.ruta(url), "peticion": cab.get("x-request-id"),
            "credencial_visible": bool(cab.get("cookie") or cab.get("authorization")) or None}


def _evento(c: dict, evidencia: str, posicion: str) -> Evento:
    detalle = c.get("sitio") or (f"{c['metodo']} {c['ruta']}" if c.get("ruta") else "")
    resumen = f"{c['cliente']}:{c['puerto_cliente']} habla con {c['servidor']}:{c['puerto_servidor']}"
    return Evento.crear(Capa.RED, "red.conversacion", c.pop("ts"), f"{resumen} {detalle}".strip(), evidencia, posicion, **c)


def leer_pcap(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    from scapy.layers.dns import DNSQR
    from scapy.layers.inet import IP, TCP, UDP
    from scapy.layers.inet6 import IPv6
    from scapy.utils import PcapReader

    abiertas: dict[tuple, dict] = {}
    todas, eventos = [], []
    with PcapReader(io.BytesIO(contenido)) as lector:
        for n, p in enumerate(lector, 1):
            if n > MAX_PAQUETES:
                raise ValueError(f"La captura pasa de {MAX_PAQUETES} paquetes: recórtala con editcap o usa Zeek.")
            ip = p.getlayer(IP) or p.getlayer(IPv6)
            tramo = p.getlayer(TCP) or p.getlayer(UDP)
            if not ip or not tramo:
                continue
            ts, carga = float(p.time), bytes(tramo.payload)
            if p.haslayer(DNSQR) and tramo.dport == 53:
                nombre = p[DNSQR].qname.decode("ascii", "replace").rstrip(".")
                eventos.append(Evento.crear(Capa.RED, "red.dns", ts, f"{ip.src} pregunta por {nombre}", evidencia,
                                            f"paquete {n}", cliente=ip.src, nombre=nombre))
            ida, vuelta = (ip.src, tramo.sport, ip.dst, tramo.dport), (ip.dst, tramo.dport, ip.src, tramo.sport)
            banderas = str(tramo.flags) if p.haslayer(TCP) else ""
            c = abiertas.get(ida) or abiertas.get(vuelta)
            if c is None or banderas == "S":
                c = {"ts": ts, "cliente": ip.src, "puerto_cliente": tramo.sport, "servidor": ip.dst,
                     "puerto_servidor": tramo.dport, "protocolo": "tcp" if banderas else "udp", "paquetes": 0,
                     "enviados": 0, "recibidos": 0, "respondio": False, "primero": n}
                abiertas[ida] = c
                abiertas.pop(vuelta, None)
                todas.append(c)
            es_cliente = (c["cliente"], c["puerto_cliente"]) == ida[:2]
            c["paquetes"] += 1
            c["fin"] = ts
            c["enviados" if es_cliente else "recibidos"] += len(carga)
            c["respondio"] |= not es_cliente and "R" not in banderas
            if es_cliente and carga and "ruta" not in c and "sitio" not in c:
                c |= http_en_claro(carga, ocultador)
                c |= {"sitio": s} if (s := nombre_tls(carga)) else {}
    return eventos + [_evento(c, evidencia, f"paquete {c.pop('primero')}") for c in todas]


def leer_zeek(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    eventos = []
    for n, linea in enumerate(contenido.decode().splitlines(), 1):
        if not linea.startswith("{"):
            continue
        d = json.loads(linea)
        ts = a_epoca(d["ts"])
        eventos.append(_evento(
            {"ts": ts, "fin": ts + d.get("duration", 0), "cliente": d["id.orig_h"], "puerto_cliente": d["id.orig_p"],
             "servidor": d["id.resp_h"], "puerto_servidor": d["id.resp_p"], "protocolo": d.get("proto", "tcp"),
             "enviados": d.get("orig_bytes", 0), "recibidos": d.get("resp_bytes", 0),
             "respondio": d.get("conn_state") not in ("S0", "REJ"), "servicio": d.get("service")}, evidencia, f"línea {n}"))
    return eventos
