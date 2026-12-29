"""Lee lo que pasó dentro de Linux y fotografía su configuración, siempre sin modificar nada."""
import json
import os
import re
import stat
import time
from collections import defaultdict
from pathlib import Path

from ark.core.event_model import Capa, Evento
from ark.core.normalization import Ocultador, a_epoca

REGISTRO = re.compile(r"^type=(\w+) msg=audit\((\d+\.\d+):(\d+)\):\s*(.*)$")
CAMPO = re.compile(r"(\w+)=(\"[^\"]*\"|'[^']*'|\S+)")
CARPETAS = ("usr/bin", "usr/sbin", "usr/local/bin", "usr/local/sbin")


def leer_sensor(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    """Formato del sensor del laboratorio: procesos creados y archivos abiertos para escribir."""
    eventos = []
    for n, linea in enumerate(contenido.decode().splitlines(), 1):
        d = json.loads(linea)
        tipo = d.pop("tipo")
        if tipo == "proceso.inicio":
            d["argumentos"] = ocultador.texto(d["argumentos"])
            resumen = f"El proceso {d['pid']} ejecuta {d['programa']} {d['argumentos']}"
        else:
            resumen = f"El proceso {d['pid']} escribe en {d['ruta']}"
        eventos.append(Evento.crear(Capa.SISTEMA, tipo, d.pop("ts"), resumen, evidencia, f"línea {n}", **d))
    return eventos


def _valor(texto: str) -> str:
    """auditd escribe entre comillas lo simple y en hexadecimal lo que lleva espacios o símbolos."""
    if texto[:1] in "\"'":
        return texto[1:-1]
    if len(texto) > 2 and len(texto) % 2 == 0 and re.fullmatch(r"[0-9A-F]+", texto):
        return bytes.fromhex(texto).decode("utf-8", "replace").replace("\0", " ")
    return texto


def leer_auditd(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    """auditd reparte cada hecho en varias líneas con el mismo número: aquí se vuelven a juntar."""
    grupos: dict[str, dict] = defaultdict(dict)
    for n, linea in enumerate(contenido.decode(errors="replace").splitlines(), 1):
        if m := REGISTRO.match(linea):
            tipo, ts, serie, resto = m.groups()
            grupo = grupos[serie]
            grupo.setdefault("ts", float(ts))
            grupo.setdefault("linea", n)
            grupo[tipo] = dict(CAMPO.findall(resto))
    eventos = []
    for serie, g in grupos.items():
        posicion = f"línea {g['linea']}, serie {serie}"
        if "EXECVE" in g:
            llamada, exe = g.get("SYSCALL", {}), g["EXECVE"]
            partes = [_valor(exe[f"a{i}"]) for i in range(int(exe.get("argc", 0))) if f"a{i}" in exe]
            programa = os.path.basename(_valor(llamada.get("exe", '""')) or (partes[0] if partes else "?"))
            argumentos = ocultador.texto(" ".join(partes[1:]))
            pid = int(llamada.get("pid", 0))
            eventos.append(Evento.crear(
                Capa.SISTEMA, "proceso.inicio", g["ts"], f"El proceso {pid} ejecuta {programa} {argumentos}", evidencia, posicion,
                pid=pid, ppid=int(llamada.get("ppid", 0)), uid=llamada.get("uid"), usuario_original=llamada.get("auid"),
                programa=programa, argumentos=argumentos))
        for tipo in ("USER_LOGIN", "USER_AUTH"):
            if tipo in g:
                bien = "res=success" in str(g[tipo]) or g[tipo].get("res", "").startswith("success")
                eventos.append(Evento.crear(Capa.SISTEMA, "sistema.acceso", g["ts"],
                                            f"Acceso al equipo {'aceptado' if bien else 'rechazado'}", evidencia, posicion,
                                            aceptado=bien, uid=g[tipo].get("uid")))
    return eventos


def _leer(archivo: Path) -> list[str] | None:
    """Líneas útiles de un archivo, o None si no existe o no hay permiso (y eso también se informa)."""
    try:
        lineas = archivo.read_text(errors="replace").splitlines()
    except OSError:
        return None
    return [x.strip() for x in lineas if x.strip() and not x.lstrip().startswith("#")]


def fotografiar(raiz: Path = Path("/")) -> bytes:
    """Copia la configuración que importa. No lee /etc/shadow ni ninguna contraseña."""
    cuentas = [x.split(":") for x in _leer(raiz / "etc/passwd") or []]
    grupos = [x.split(":") for x in _leer(raiz / "etc/group") or []]
    especiales, abiertas = [], []
    for carpeta in CARPETAS:
        lugar = raiz / carpeta
        if not lugar.is_dir():
            continue
        if lugar.stat().st_mode & stat.S_IWOTH:
            abiertas.append(f"/{carpeta}")
        for archivo in lugar.iterdir():
            info = archivo.lstat()
            if stat.S_ISREG(info.st_mode) and info.st_mode & stat.S_ISUID:
                especiales.append({"ruta": f"/{carpeta}/{archivo.name}", "uid": info.st_uid})
    sudo = _leer(raiz / "etc/sudoers")
    return json.dumps({
        "fotografia": 1, "ts": time.time(), "raiz": str(raiz),
        "cuentas": [{"nombre": c[0], "uid": int(c[2]), "gid": int(c[3]), "shell": c[6]} for c in cuentas if len(c) == 7],
        "grupos": [{"nombre": g[0], "gid": int(g[2]), "miembros": [m for m in g[3].split(",") if m]} for g in grupos if len(g) == 4],
        "sudo": sudo, "ssh": _leer(raiz / "etc/ssh/sshd_config"), "suid": especiales, "carpetas_abiertas": abiertas,
    }, ensure_ascii=False).encode()


def leer_foto(contenido: bytes, evidencia: str, ocultador: Ocultador) -> list[Evento]:
    d = json.loads(contenido)
    return [Evento.crear(Capa.SISTEMA, "sistema.foto", a_epoca(d.pop("ts")), f"Configuración de Linux en {d['raiz']}",
                         evidencia, "archivo completo", **d)]
