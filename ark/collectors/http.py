"""Lee tráfico HTTP: archivos HAR del navegador, registros JSON de la aplicación y registros de acceso."""
import json
import re
from http.cookies import CookieError, SimpleCookie

from ark.core.event_model import Capa, Evento, huella
from ark.core.normalization import Ocultador, a_epoca

CAMPOS_DUENO = ("propietario", "owner", "owner_id", "user_id")
ACCESO = re.compile(r'^(?P<ip>\S+) \S+ (?P<usuario>\S+) \[(?P<hora>[^\]]+)\] "(?P<metodo>[A-Z]+) (?P<url>\S+) [^"]*" (?P<estado>\d{3})')


def cabeceras(lista: list[dict]) -> dict[str, str]:
    return {c["name"].lower(): c["value"] for c in lista}


def sesion_de(texto: str) -> str | None:
    """Valor de la cookie de sesión. Si hay varias, prefiere la que se llama como una sesión."""
    try:
        galletas = SimpleCookie(texto)
    except CookieError:
        return None
    nombres = sorted(galletas, key=lambda n: not re.search(r"ses|sid|auth|token", n, re.I))
    return galletas[nombres[0]].value if nombres else None


def dueno_de(cuerpo: str) -> str | None:
    """Busca en una respuesta JSON quién es el propietario. El resto del cuerpo no se guarda."""
    try:
        datos = json.loads(cuerpo)
    except ValueError:
        return None
    return next((str(datos[c]) for c in CAMPOS_DUENO if c in datos), None) if isinstance(datos, dict) else None


def evento_http(evidencia: str, posicion: str, ocultador: Ocultador, *, ts: float, metodo: str, url: str, estado: int,
                pide: dict, responde: dict, cuerpo: str, precision: float = 0.001, duracion: float = 0.0,
                identidad: str | None = None) -> Evento:
    """Forma común de una petición vista desde el cliente, venga de un HAR o de Burp."""
    sesion = ocultador.huella(sesion_de(pide.get("cookie", "")) or pide.get("authorization"))
    ruta = ocultador.ruta(url)
    return Evento.crear(
        Capa.WEB, "http.cliente", ts, f"{identidad or sesion or 'anónimo'} pide {metodo} {ruta} y recibe {estado}",
        evidencia, posicion, precision, metodo=metodo, ruta=ruta, estado=estado, fin=ts + duracion, sesion=sesion,
        sesion_nueva=ocultador.huella(sesion_de(responde.get("set-cookie", ""))), identidad=identidad or sesion,
        peticion=pide.get("x-request-id"), dueno=dueno_de(cuerpo), cuerpo=huella(cuerpo)[:16] if cuerpo else None)


def leer_har(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    eventos = []
    for i, e in enumerate(json.loads(contenido)["log"]["entries"]):
        pide, responde = e["request"], e["response"]
        eventos.append(evento_http(
            evidencia, f"entrada {i + 1}", ocultador, ts=a_epoca(e["startedDateTime"]), duracion=e.get("time", 0) / 1000,
            metodo=pide["method"], url=pide["url"], estado=responde["status"], pide=cabeceras(pide["headers"]),
            responde=cabeceras(responde["headers"]), cuerpo=responde.get("content", {}).get("text") or "",
            identidad=e.get("_identidad")))
    return eventos


def leer_servidor(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    """Una línea JSON por hecho: peticiones, sesiones y cambios de rol."""
    frases = {"http.servidor": "El servidor atiende {metodo} {ruta} de {usuario} y responde {estado}",
              "sesion.abierta": "{usuario} abre sesión con el rol {rol}", "sesion.cerrada": "{usuario} cierra su sesión",
              "rol.cambiado": "{por} cambia el rol de {usuario}: {antes} por {despues}"}
    eventos = []
    for n, linea in enumerate(contenido.decode().splitlines(), 1):
        if not linea.strip():
            continue
        d = json.loads(linea)
        tipo, ts = d.pop("tipo"), a_epoca(d.pop("ts"))
        if "ruta" in d:
            d["ruta"] = ocultador.ruta(d["ruta"])
        resumen = frases.get(tipo, tipo).format_map({"usuario": "alguien", **d})
        capa = Capa.WEB if tipo.startswith("http.") else Capa.IDENTIDAD
        eventos.append(Evento.crear(capa, tipo, ts, resumen, evidencia, f"línea {n}", **d))
    return eventos


def leer_acceso(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    """Formato «combined» de Nginx y Apache. Solo tiene segundos enteros, y así se anota su precisión."""
    eventos = []
    for n, linea in enumerate(contenido.decode(errors="replace").splitlines(), 1):
        m = ACCESO.match(linea)
        if not m:
            continue
        usuario = None if m["usuario"] == "-" else m["usuario"]
        ruta = ocultador.ruta(m["url"])
        eventos.append(Evento.crear(
            Capa.WEB, "http.servidor", a_epoca(m["hora"]), f"El servidor atiende {m['metodo']} {ruta} y responde {m['estado']}",
            evidencia, f"línea {n}", 1.0, metodo=m["metodo"], ruta=ruta, estado=int(m["estado"]), usuario=usuario, ip=m["ip"]))
    return eventos
