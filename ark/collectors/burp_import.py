"""Lee el historial que Burp Suite exporta con «Save items»: un XML con cada petición en base64."""
import base64
import xml.etree.ElementTree as ET
from datetime import datetime

from ark.core.event_model import Evento
from ark.core.normalization import Ocultador, a_epoca

from .http import evento_http


def _partir(mensaje: str) -> tuple[dict[str, str], str]:
    """Separa un mensaje HTTP en cabeceras y cuerpo."""
    cabeza, _, cuerpo = mensaje.replace("\r\n", "\n").partition("\n\n")
    pares = (linea.partition(":") for linea in cabeza.split("\n")[1:])
    return {nombre.strip().lower(): valor.strip() for nombre, _, valor in pares}, cuerpo


def _texto(nodo: ET.Element | None) -> str:
    if nodo is None or not nodo.text:
        return ""
    if nodo.get("base64") == "true":
        return base64.b64decode(nodo.text).decode("utf-8", "replace")
    return nodo.text


def leer_burp(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    texto = contenido.decode("utf-8")
    # Burp incluye un DOCTYPE inofensivo; una ENTITY, en cambio, solo serviría para atacar al lector.
    if "<!ENTITY" in texto:
        raise ValueError("El XML define entidades y se rechaza por seguridad.")
    zona = datetime.now().astimezone().tzinfo
    eventos = []
    for i, item in enumerate(ET.fromstring(texto).iter("item"), 1):
        pide, _ = _partir(_texto(item.find("request")))
        responde, cuerpo = _partir(_texto(item.find("response")))
        eventos.append(evento_http(
            evidencia, f"item {i}", ocultador, ts=a_epoca(item.findtext("time", ""), zona), precision=1.0,
            metodo=item.findtext("method", "GET"), url=item.findtext("url", ""),
            estado=int(item.findtext("status") or 0), pide=pide, responde=responde, cuerpo=cuerpo))
    return eventos
