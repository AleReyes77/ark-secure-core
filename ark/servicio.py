"""El caso de uso completo: lo que hacen por igual la línea de comandos y la API."""
import re
import time
import unicodedata
import uuid
from pathlib import Path

from ark import configuracion as cfg
from ark.analyzers import analizar, identity
from ark.collectors import TIPOS, adivinar
from ark.core import storage as t
from ark.core.causal_engine import aplicar, cadena, construir_grafo, faltantes, respaldar
from ark.core.correlation import relacionar
from ark.core.event_model import Capa, Evento, Nivel, Relacion
from ark.core.evidence import Boveda, cadena_rota
from ark.core.normalization import Ocultador
from ark.replay import scenarios
from ark.replay.snapshots import ejecutar
from ark.replay.validation import Experimento, prueba_de_regresion


class NoPermitido(Exception):
    """La acción está fuera del alcance autorizado del caso."""


class NoExiste(Exception):
    """No hay un caso, escenario o tipo de evidencia con ese nombre."""


class Servicio:
    def __init__(self, direccion: str | None = None, carpeta: Path | None = None):
        self.ocultador = Ocultador(cfg.secreto("ocultador"))
        self.boveda = Boveda((carpeta or cfg.DATOS) / "boveda")
        self.almacen = t.Almacen(direccion or cfg.base_de_datos())

    def casos(self) -> list[dict]:
        return self.almacen.filas(t.casos, orden="creado")[::-1]

    def caso(self, caso: str) -> dict:
        for c in self.casos():
            if c["id"] == caso:
                return c
        raise NoExiste(f"No hay ningún caso {caso!r}.")

    def crear_caso(self, nombre: str, actor: str, *, activo: bool = False, autoriza: str = "",
                   publicos: list[str] | None = None) -> dict:
        """Todo caso nace pasivo. Para experimentar hace falta el nombre de quien lo autoriza."""
        if activo and not autoriza.strip():
            raise NoPermitido("Un caso activo necesita el nombre de quien autoriza las pruebas.")
        sin_acentos = unicodedata.normalize("NFKD", nombre.lower()).encode("ascii", "ignore").decode()
        base = re.sub(r"[^a-z0-9]+", "-", sin_acentos)[:28].strip("-") or "caso"
        fila = {"id": f"{base}-{uuid.uuid4().hex[:6]}", "nombre": nombre.strip()[:200] or "Caso sin nombre", "creado": time.time(),
                "alcance": {"activo": activo, "autoriza": autoriza.strip(), "publicos": publicos}}
        self.almacen.agregar(t.casos, [fila])
        self.almacen.anotar(fila["id"], actor, "crear caso", alcance=fila["alcance"])
        return fila

    def importar(self, caso: str, nombre: str, contenido: bytes, actor: str, tipo: str | None = None,
                 origen: str = "archivo") -> dict:
        """Guarda primero el original y después lo interpreta: si la lectura falla, la evidencia no se pierde."""
        self.caso(caso)
        if len(contenido) > cfg.MAX_EVIDENCIA:
            raise NoPermitido(f"El archivo pasa de {cfg.MAX_EVIDENCIA // 1024 // 1024} MB.")
        tipo = tipo or adivinar(nombre, contenido[:65536])
        if tipo not in TIPOS:
            raise ValueError("No reconozco este tipo de evidencia. Tipos: " + ", ".join(TIPOS))
        clave = self.boveda.guardar(contenido)
        if any(e["huella"] == clave for e in self.almacen.filas(t.evidencias, caso)):
            return {"huella": clave, "tipo": tipo, "eventos": 0, "repetida": True}
        eventos = TIPOS[tipo][1](contenido, clave, self.ocultador)
        if len(eventos) > cfg.MAX_EVENTOS:
            raise NoPermitido(f"El archivo tiene más de {cfg.MAX_EVENTOS} eventos: divídelo por fechas.")
        self.almacen.agregar(t.evidencias, [{"caso": caso, "huella": clave, "nombre": Path(nombre).name[:200], "tipo": tipo,
                                             "origen": origen[:200], "tamano": len(contenido), "recibida": time.time()}])
        self.almacen.agregar(t.eventos, [{"caso": caso, "id": e.id, "ts": e.ts, "datos": e.a_dict()} for e in eventos])
        self.almacen.anotar(caso, actor, "importar evidencia", huella=clave, tipo=tipo, nombre=Path(nombre).name, eventos=len(eventos))
        return {"huella": clave, "tipo": tipo, "eventos": len(eventos), "repetida": False}

    def eventos(self, caso: str) -> list[Evento]:
        filas = self.almacen.filas(t.eventos, caso, "ts")
        return [Evento(**{**f["datos"], "capa": Capa(f["datos"]["capa"])}) for f in filas]

    def analizar(self, caso: str, actor: str) -> dict:
        """Rehace relaciones y hallazgos desde cero, y les aplica el último experimento de cada escenario."""
        alcance, eventos = self.caso(caso)["alcance"], self.eventos(caso)
        hallazgos = analizar(eventos, alcance)
        relaciones = relacionar(eventos)
        apoyos = respaldar(eventos, relaciones, hallazgos)
        ultimos = {x["datos"]["escenario"]: x["datos"] for x in self.almacen.filas(t.experimentos, caso, "n")}
        for experimento in ultimos.values():
            relaciones = aplicar(eventos, relaciones, hallazgos, experimento)
        todas = relaciones + apoyos
        grafo = construir_grafo(eventos, todas, hallazgos)
        self.almacen.reemplazar(t.relaciones, caso, [{"caso": caso, "datos": r.a_dict()} for r in todas])
        self.almacen.reemplazar(t.hallazgos, caso, [
            {"caso": caso, "id": h.id, "datos": {**h.a_dict(), "cadena": cadena(grafo, h.id)}} for h in hallazgos])
        self.almacen.anotar(caso, actor, "analizar", eventos=len(eventos), relaciones=len(todas), hallazgos=len(hallazgos))
        return {"eventos": len(eventos), "relaciones": len(todas), "hallazgos": len(hallazgos)}

    def experimentar(self, caso: str, escenario: str, actor: str, veces: int = 5) -> dict:
        """Prueba activa: solo con autorización, y siempre contra el laboratorio, nunca contra un sitio real."""
        alcance = self.caso(caso)["alcance"]
        if not alcance["activo"]:
            raise NoPermitido("Este caso es pasivo. Crea uno activo, con el nombre de quien autoriza, para experimentar.")
        try:
            plan = scenarios.cargar(escenario)
        except KeyError as e:
            raise NoExiste(e.args[0]) from None
        resultado = Experimento(plan, max(3, min(veces, 20)), alcance["publicos"]).correr()
        self.almacen.agregar(t.experimentos, [{"caso": caso, "creado": time.time(), "datos": resultado}])
        self.almacen.anotar(caso, actor, "experimentar", escenario=escenario, celdas=resultado["celdas"], estado=resultado["estado"])
        self.analizar(caso, actor)
        return resultado

    def verificar(self, caso: str) -> dict:
        """Recalcula la huella de cada evidencia y recorre la cadena de la bitácora."""
        registros = self.almacen.filas(t.bitacora, caso, "n")
        alteradas = [e["nombre"] for e in self.almacen.filas(t.evidencias, caso) if not self.boveda.intacta(e["huella"])]
        rota = cadena_rota(registros)
        return {"integra": not alteradas and rota is None, "alteradas": alteradas, "cadena_rota": rota,
                "registros": len(registros), "sello": registros[-1]["huella"] if registros else None}

    def completo(self, caso: str) -> dict:
        """Todo lo que necesitan el panel y el informe, en una sola respuesta."""
        eventos = self.eventos(caso)
        datos = {n: [f["datos"] for f in self.almacen.filas(tabla, caso)]
                 for n, tabla in (("relaciones", t.relaciones), ("hallazgos", t.hallazgos), ("experimentos", t.experimentos))}
        for x in datos["experimentos"]:
            for fila in (x["base"], *x["intervenciones"]):
                fila.pop("firmas", None)
        relaciones = [Relacion(**{**r, "nivel": Nivel(r["nivel"])}) for r in datos["relaciones"]]
        alcance = self.caso(caso)
        return {"caso": alcance, "evidencias": self.almacen.filas(t.evidencias, caso, "recibida"),
                "eventos": [e.a_dict() for e in eventos], **datos, "identidades": identity.mapa(eventos),
                "faltantes": faltantes(eventos, relaciones, alcance["alcance"]),
                "bitacora": self.almacen.filas(t.bitacora, caso, "n")}

    def regresion(self, caso: str, escenario: str) -> str:
        """Texto de la prueba de pytest que vigila que el fallo no vuelva."""
        for x in reversed(self.almacen.filas(t.experimentos, caso, "n")):
            if x["datos"]["escenario"] == escenario and x["datos"]["minima"]:
                return prueba_de_regresion(x["datos"])
        raise NoExiste(f"El caso no tiene un experimento «{escenario}» que haya reproducido el fallo.")

    def demostracion(self, actor: str) -> dict:
        """Provoca un incidente real en el laboratorio, lo investiga y lo pone a prueba."""
        caso = self.crear_caso("Beto exporta sin permiso", actor, activo=True, autoriza="Laboratorio propio",
                               publicos=["/api/documentos/3"])
        nombres = {"har": "navegador.har", "servidor": "aplicacion.jsonl", "sensor": "sistema.jsonl", "pcap": "red.pcap"}
        for tipo, contenido in ejecutar(scenarios.cargar("rol-obsoleto")["pasos"], con_red=True).items():
            self.importar(caso["id"], nombres[tipo], contenido, actor, tipo, "celda del laboratorio")
        self.analizar(caso["id"], actor)
        self.experimentar(caso["id"], "rol-obsoleto", actor)
        return caso
