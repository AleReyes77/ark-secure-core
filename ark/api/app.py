"""La API: el mismo servicio de siempre, detrás de una puerta con dos llaves (operador y lector)."""
import hmac
import os
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ark import __version__
from ark import configuracion as cfg
from ark.collectors import TIPOS
from ark.core.evidence import EvidenciaAlterada
from ark.replay import scenarios
from ark.reporting.report import markdown
from ark.servicio import NoExiste, NoPermitido, Servicio

PANEL = cfg.RAIZ / "apps" / "dashboard" / "dist"
CABECERAS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; "
                               "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
    "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin",
}


class CasoNuevo(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    activo: bool = False
    autoriza: str = Field("", max_length=200)
    publicos: list[str] | None = Field(None, max_length=500)


class Pedido(BaseModel):
    escenario: str = Field(max_length=60)
    veces: int = Field(5, ge=3, le=20)


def crear_app(servicio: Servicio | None = None, llaves: dict[str, str] | None = None) -> FastAPI:
    ark = servicio or Servicio()
    llaves = llaves or {rol: cfg.secreto(rol) for rol in ("operador", "lector")}
    app = FastAPI(title="Ark Secure Core", version=__version__, docs_url=None, redoc_url=None)
    # Solo responde a su propio nombre: así una página ajena no puede hacerse pasar por este servidor.
    anfitriones = ["127.0.0.1", "localhost", *filter(None, os.environ.get("ARK_ANFITRIONES", "").split(","))]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=anfitriones)

    @app.middleware("http")
    async def proteger(pedido: Request, seguir):
        respuesta = await seguir(pedido)
        respuesta.headers.update(CABECERAS)
        return respuesta

    def quien(authorization: Annotated[str, Header()] = "") -> str:
        """Compara las llaves en tiempo constante, para no revelar cuántas letras acertó alguien."""
        for rol, llave in llaves.items():
            if hmac.compare_digest(authorization.encode(), f"Bearer {llave}".encode()):
                return rol
        raise HTTPException(401, "Falta la llave de acceso o no es correcta.")

    def operador(rol: Annotated[str, Depends(quien)]) -> str:
        if rol != "operador":
            raise HTTPException(403, "La llave de lector no puede hacer cambios.")
        return rol

    Lector, Operador = Annotated[str, Depends(quien)], Annotated[str, Depends(operador)]

    @app.exception_handler(NoPermitido)
    @app.exception_handler(NoExiste)
    @app.exception_handler(ValueError)
    @app.exception_handler(EvidenciaAlterada)
    async def explicar(_: Request, error: Exception) -> JSONResponse:
        codigo = {NoPermitido: 403, NoExiste: 404, EvidenciaAlterada: 409}.get(type(error), 422)
        return JSONResponse({"detail": str(error)[:300]}, codigo)

    @app.get("/api/salud")
    def salud() -> dict:
        return {"nombre": "Ark Secure Core", "version": __version__}

    @app.get("/api/inicio")
    def inicio(rol: Lector) -> dict:
        esc = [{k: e[k] for k in ("id", "titulo", "pregunta")} for e in scenarios.lista()]
        return {"rol": rol, "casos": ark.casos(), "tipos": {k: v[0] for k, v in TIPOS.items()}, "escenarios": esc}

    @app.post("/api/casos", status_code=201)
    def crear(datos: CasoNuevo, rol: Operador) -> dict:
        return ark.crear_caso(datos.nombre, rol, activo=datos.activo, autoriza=datos.autoriza, publicos=datos.publicos)

    @app.post("/api/demostracion", status_code=201)
    def demostracion(rol: Operador) -> dict:
        return ark.demostracion(rol)

    @app.get("/api/casos/{caso}")
    def ver(caso: str, rol: Lector) -> dict:
        return ark.completo(caso)

    @app.post("/api/casos/{caso}/evidencias", status_code=201)
    async def importar(caso: str, nombre: str, pedido: Request, rol: Operador, tipo: str | None = None) -> dict:
        """Recibe el archivo por partes y corta en cuanto pasa del límite, sin llenar la memoria."""
        contenido = bytearray()
        async for parte in pedido.stream():
            contenido += parte
            if len(contenido) > cfg.MAX_EVIDENCIA:
                raise HTTPException(413, "El archivo es demasiado grande.")
        hecho = await run_in_threadpool(ark.importar, caso, nombre, bytes(contenido), rol, tipo, "panel web")
        await run_in_threadpool(ark.analizar, caso, rol)
        return hecho

    @app.post("/api/casos/{caso}/experimentos", status_code=201)
    def experimentar(caso: str, datos: Pedido, rol: Operador) -> dict:
        resultado = ark.experimentar(caso, datos.escenario, rol, datos.veces)
        return {k: resultado[k] for k in ("escenario", "estado", "minima", "celdas", "segundos")}

    @app.get("/api/casos/{caso}/integridad")
    def integridad(caso: str, rol: Lector) -> dict:
        ark.caso(caso)
        return ark.verificar(caso)

    @app.get("/api/casos/{caso}/informe", response_class=PlainTextResponse)
    def informe(caso: str, rol: Lector) -> str:
        return markdown(ark.completo(caso), ark.verificar(caso))

    @app.get("/api/casos/{caso}/regresion", response_class=PlainTextResponse)
    def regresion(caso: str, escenario: str, rol: Lector) -> str:
        return ark.regresion(caso, escenario)

    if PANEL.is_dir():
        app.mount("/", StaticFiles(directory=PANEL, html=True))
    return app
