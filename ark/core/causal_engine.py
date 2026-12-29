"""El motor causal: formula hipótesis, las juzga con experimentos y separa lo probado de lo supuesto."""
import heapq
from collections import Counter
from dataclasses import replace
from math import comb

import networkx as nx

from .event_model import Capa, Evento, Hallazgo, Nivel, Relacion

UMBRAL = 0.05
EVITA, NO_EVITA = "lo evita", "no lo evita"
FUENTES = (
    (("http.cliente",), "No hay tráfico del navegador", "No se sabe qué pidió cada persona.", "Importa un HAR o un XML de Burp."),
    (("http.servidor",), "No hay registro del servidor", "No se sabe cómo atendió la aplicación cada petición.",
     "Importa el registro de la aplicación o el de acceso."),
    (("red.",), "No hay captura de red", "No se puede contrastar el registro con lo que viajó.", "Importa un PCAP o conn.log de Zeek."),
    (("sesion.", "rol."), "No hay cambios de identidad", "No se sabe qué rol tenía cada quien ni cuándo cambió.",
     "Registra aperturas de sesión y cambios de rol en el servidor."),
    (("proceso.", "archivo.", "sistema."), "No hay eventos del sistema operativo",
     "No se sabe si una petición creó procesos o tocó archivos.", "Activa auditd o el sensor del laboratorio."),
)


def construir_grafo(eventos: list[Evento], relaciones: list[Relacion], hallazgos: list[Hallazgo]) -> nx.DiGraph:
    """Eventos y hallazgos son los puntos; las relaciones, las flechas."""
    grafo = nx.DiGraph()
    grafo.add_nodes_from(e.id for e in eventos)
    grafo.add_nodes_from(h.id for h in hallazgos)
    grafo.add_edges_from((r.origen, r.destino, {"nivel": int(r.nivel)}) for r in relaciones)
    return grafo


def cadena(grafo: nx.DiGraph, destino: str, minimo: Nivel = Nivel.IDENTIFICADOR) -> dict[str, int]:
    """Todo lo que lleva hasta `destino`. Una cadena vale lo que su eslabón más débil."""
    mejor = {destino: int(Nivel.DEMOSTRADA)}
    cola = [(-mejor[destino], destino)]
    while cola:
        fuerza, nodo = heapq.heappop(cola)
        if -fuerza < mejor[nodo]:
            continue
        for previo in grafo.predecessors(nodo):
            nueva = min(-fuerza, grafo.edges[previo, nodo]["nivel"])
            if nueva >= minimo and nueva > mejor.get(previo, 0):
                mejor[previo] = nueva
                heapq.heappush(cola, (-nueva, previo))
    del mejor[destino]
    return mejor


def fisher(con: int, total_con: int, sin: int, total_sin: int) -> float:
    """Probabilidad de ver esta diferencia, o una mayor, si la intervención no cambiara nada."""
    aciertos = con + sin
    casos = sum(comb(total_con, k) * comb(total_sin, aciertos - k) for k in range(con, min(total_con, aciertos) + 1))
    return casos / comb(total_con + total_sin, aciertos)


def veredicto(base: int, total: int, con_cambio: int, total_cambio: int, es_arreglo: bool = False) -> str:
    """Compara los ensayos sin tocar nada con los ensayos en que se cambió una sola cosa."""
    if base < total:
        return "no reproducido"
    if con_cambio == total_cambio:
        return NO_EVITA if es_arreglo else "irrelevante"
    if con_cambio == 0 and fisher(base, total, con_cambio, total_cambio) <= UMBRAL:
        return EVITA if es_arreglo else "necesaria"
    return "no concluyente"


def formular(pasos: list[dict], intervenciones: list[dict]) -> list[dict]:
    """Una hipótesis por paso y por intervención, cada una con la explicación rival que debe vencer."""
    hipotesis = [{"id": f"omitir:{p['id']}", "paso": p["id"], "texto": f"Quitar «{p['texto']}»",
                  "rival": "El efecto ocurre igual sin este paso: solo coincidió en el tiempo."} for p in pasos]
    return hipotesis + [{"id": i["id"], "paso": None, "texto": i["texto"],
                         "rival": "El efecto ocurre igual con este cambio: el problema está en otra parte."}
                        for i in intervenciones]


def cambio_de_firma(firma: str, base: list[Counter], sin_paso: list[Counter]) -> Nivel | None:
    """¿Qué pasó con un evento al quitar un paso? None significa que no se puede decidir.

    Solo cuenta como demostrado si desaparece del todo: que ocurra menos veces puede ser simple azar.
    """
    antes, despues = [c[firma] for c in base], [c[firma] for c in sin_paso]
    if not antes or not despues or min(antes) == 0:
        return None
    if max(despues) == 0 and fisher(len(antes), len(antes), 0, len(despues)) <= UMBRAL:
        return Nivel.DEMOSTRADA
    repetido = max(antes) > 1 and min(despues) < min(antes)
    return Nivel.REFUTADA if min(despues) > 0 and not repetido else None


def aplicar(eventos: list[Evento], relaciones: list[Relacion], hallazgos: list[Hallazgo],
            experimento: dict) -> list[Relacion]:
    """Sube o baja cada relación según el experimento y une los pasos con el hallazgo que provocan."""
    por_id = {e.id: e for e in eventos}
    base = [Counter(c) for c in experimento["base"]["firmas"]]
    sin_paso = {i["paso"]: i for i in experimento["intervenciones"] if i["paso"]}
    nuevas = []
    for r in relaciones:
        a, b = por_id.get(r.origen), por_id.get(r.destino)
        prueba = sin_paso.get((a.datos.get("peticion") or "").removeprefix("ark-")) if a else None
        nivel = cambio_de_firma(b.firma, base, [Counter(c) for c in prueba["firmas"]]) if prueba and b else None
        if nivel is Nivel.DEMOSTRADA:
            r = replace(r, nivel=nivel, porque=r.porque + " En la réplica, al quitar el primero desapareció el segundo.")
        elif nivel is Nivel.REFUTADA and r.nivel <= Nivel.IDENTIFICADOR:
            r = replace(r, nivel=nivel, porque=r.porque + " En la réplica, el segundo ocurrió igual sin el primero.")
        nuevas.append(r)
    clientes = {(e.datos.get("peticion") or "").removeprefix("ark-"): e for e in eventos if e.tipo == "http.cliente"}
    for h in hallazgos:
        if h.regla != experimento["regla"]:
            continue
        h.estado = experimento["estado"]
        for paso, i in sin_paso.items():
            nivel = {"necesaria": Nivel.DEMOSTRADA, "redundante": Nivel.DEMOSTRADA,
                     "irrelevante": Nivel.REFUTADA}.get(i["veredicto"])
            if paso in clientes and nivel is not None:
                nuevas.append(Relacion(clientes[paso].id, h.id, "experimento", nivel,
                                       f"Sin este paso el efecto ocurrió {i['aciertos']} de {i['total']} veces: {i['veredicto']}."))
    return nuevas


def respaldar(eventos: list[Evento], relaciones: list[Relacion], hallazgos: list[Hallazgo]) -> list[Relacion]:
    """Une cada hallazgo con sus registros y lo marca «corroborado» si dos fuentes distintas lo sostienen."""
    fuente = {e.id: e.evidencia for e in eventos}
    firmes = [r for r in relaciones if r.nivel >= Nivel.MECANISMO]
    apoyos = []
    for h in hallazgos:
        propios = set(h.eventos)
        if h.estado == "sospecha" and any(
                (r.origen in propios or r.destino in propios) and fuente[r.origen] != fuente[r.destino] for r in firmes):
            h.estado = "corroborado"
        apoyos += [Relacion(e, h.id, "respalda", Nivel.MECANISMO, "El hallazgo se apoya en este registro.") for e in h.eventos]
    return apoyos


def faltantes(eventos: list[Evento], relaciones: list[Relacion], alcance: dict) -> list[dict]:
    """Lo que el caso no puede responder, y qué haría falta para responderlo."""
    huecos = [{"tema": tema, "efecto": efecto, "remedio": remedio} for tipos, tema, efecto, remedio in FUENTES
              if not any(e.tipo.startswith(tipos) for e in eventos)]
    con_origen = {r.destino for r in relaciones if r.nivel >= Nivel.IDENTIFICADOR}
    con_destino = {r.origen for r in relaciones if r.regla in ("misma-peticion", "peticion-parecida")}
    solas = sum(e.tipo == "http.cliente" and e.id not in con_destino for e in eventos)
    if solas and any(e.tipo == "http.servidor" for e in eventos):
        huecos.append({"tema": f"{solas} peticiones sin registro del servidor", "remedio": "Propaga X-Request-Id hasta el registro.",
                       "efecto": "No se sabe cómo las atendió la aplicación."})
    sueltos = sum(e.capa == Capa.SISTEMA and e.tipo != "sistema.foto" and e.id not in con_origen for e in eventos)
    if sueltos:
        huecos.append({"tema": f"{sueltos} eventos del sistema sin origen conocido", "remedio": "Registra proceso e hilo en el servidor.",
                       "efecto": "Pueden ser tareas ajenas a la aplicación o acciones sin registrar."})
    if any(e.tipo == "http.cliente" for e in eventos) and alcance.get("publicos") is None:
        huecos.append({"tema": "No se declaró qué recursos son públicos", "remedio": "Añade la lista «publicos» al alcance del caso.",
                       "efecto": "Un acceso a datos de otra persona podría estar permitido."})
    return huecos
