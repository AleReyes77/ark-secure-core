"""Aplicación de laboratorio con tres fallos puestos a propósito. No la publiques nunca.

ARK_CORREGIDA=1 enciende la versión corregida, para comparar antes y después.
"""
import json
import os
import secrets
import subprocess
import threading
import time
from hashlib import sha256
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CELDA = Path(os.environ["ARK_CELDA"])
CORREGIDA = os.environ.get("ARK_CORREGIDA") == "1"
ESTADO = json.loads((CELDA / "estado.json").read_text())
SESIONES: dict[str, dict] = {}
REGISTRO = open(CELDA / "servidor.jsonl", "a", buffering=1)  # noqa: SIM115


class Aplicacion(BaseHTTPRequestHandler):
    def registrar(self, tipo: str, **datos) -> None:
        fila = {"tipo": tipo, "ts": time.time(), "pid": os.getpid(), "hilo": threading.get_native_id(),
                "peticion": self.headers.get("X-Request-Id"), **datos}
        REGISTRO.write(json.dumps(fila) + "\n")

    def atender(self) -> None:
        """Averigua quién pide, llama a la acción que toca, responde y deja constancia."""
        inicio = time.time()
        galleta = SimpleCookie(self.headers.get("Cookie", "")).get("sesion")
        self.llave = galleta.value if galleta else ""
        self.sesion = SESIONES.get(self.llave, {})
        self.exige, self.galleta = None, None
        largo = int(self.headers.get("Content-Length") or 0)
        self.cuerpo = json.loads(self.rfile.read(largo)) if largo else {}
        partes = self.path.strip("/").split("/")
        accion = getattr(self, f"{self.command.lower()}_{partes[1]}", None) if len(partes) > 1 else None
        estado, respuesta = accion(*partes[2:]) if accion else (404, {"error": "No existe"})
        contenido = json.dumps(respuesta, ensure_ascii=False).encode()
        self.registrar("http.servidor", ts=inicio, fin=time.time(), metodo=self.command, ruta=self.path, estado=estado,
                       usuario=self.sesion.get("usuario"), rol=self.sesion.get("rol"), exige=self.exige,
                       sesion=self.etiqueta(self.llave), puerto_cliente=self.client_address[1])
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(contenido)))
        if self.galleta is not None:
            self.send_header("Set-Cookie", f"sesion={self.galleta}; HttpOnly; SameSite=Strict; Path=/")
        self.end_headers()
        self.wfile.write(contenido)

    do_GET = do_POST = atender

    @staticmethod
    def etiqueta(llave: str) -> str | None:
        """El registro nunca guarda la sesión real, solo una marca corta para reconocerla."""
        return sha256(llave.encode()).hexdigest()[:10] if llave else None

    def rol(self) -> str | None:
        if CORREGIDA:
            return ESTADO["usuarios"].get(self.sesion.get("usuario"))
        return self.sesion.get("rol")  # FALLO 2: usa el rol copiado al entrar, aunque ya haya cambiado.

    def get_estado(self):
        return 200, {"funciona": True}

    def post_entrar(self):
        usuario = self.cuerpo.get("usuario")
        if usuario not in ESTADO["usuarios"] or not secrets.compare_digest(self.cuerpo.get("clave", ""), ESTADO["clave"]):
            return 401, {"error": "Usuario o clave incorrectos"}
        self.galleta = self.llave = secrets.token_urlsafe(24)
        self.sesion = SESIONES[self.llave] = {"usuario": usuario, "rol": ESTADO["usuarios"][usuario]}
        self.registrar("sesion.abierta", sesion=self.etiqueta(self.llave), **self.sesion)
        return 200, {"usuario": usuario}

    def post_salir(self):
        self.registrar("sesion.cerrada", sesion=self.etiqueta(self.llave), usuario=self.sesion.get("usuario"))
        self.galleta = ""
        if CORREGIDA:  # FALLO 3: sin esta línea, la sesión solo se borra en el navegador.
            SESIONES.pop(self.llave, None)
        return 200, {"adios": True}

    def get_documentos(self, numero: str = ""):
        documento = ESTADO["documentos"].get(numero)
        if not self.sesion:
            return 401, {"error": "Entra primero"}
        if not documento:
            return 404, {"error": "No existe"}
        ajeno = documento["propietario"] != self.sesion["usuario"] and not documento.get("publico")
        if CORREGIDA and ajeno:  # FALLO 1: la versión vulnerable nunca mira de quién es el documento.
            return 404, {"error": "No existe"}
        return 200, documento

    def post_roles(self, usuario: str = ""):
        self.exige = "administrador"
        if self.rol() != self.exige:
            return 403, {"error": "Solo un administrador cambia roles"}
        antes, ESTADO["usuarios"][usuario] = ESTADO["usuarios"][usuario], self.cuerpo["rol"]
        self.registrar("rol.cambiado", usuario=usuario, antes=antes, despues=self.cuerpo["rol"], por=self.sesion["usuario"])
        return 200, {"usuario": usuario, "rol": self.cuerpo["rol"]}

    def post_exportar(self):
        self.exige = "auditor"
        if self.rol() != self.exige:
            return 403, {"error": "Solo un auditor exporta"}
        subprocess.run(["tar", "-cf", str(CELDA / "exportacion.tar"), "-C", str(CELDA), "estado.json"], check=True)
        return 200, {"archivo": "exportacion.tar"}

    def log_message(self, *_):
        """Calla el registro de consolas que trae http.server: ya hay uno propio."""


def latido() -> None:
    """Tarea de fondo ajena a las peticiones: sirve para ver si el motor cae en una coincidencia."""
    while True:
        (CELDA / "latido.txt").write_text(str(time.time()))
        time.sleep(0.012)


if __name__ == "__main__":
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Aplicacion)
    threading.Thread(target=latido, daemon=True).start()
    (CELDA / "puerto.txt").write_text(str(servidor.server_address[1]))
    servidor.serve_forever()
