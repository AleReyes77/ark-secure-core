"""Propone relaciones entre eventos. Cada regla dice qué dato las une y qué tan fuerte es ese dato."""
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterator

from .event_model import Capa, Evento, Nivel, Relacion

HOLGURA = 0.005  # segundos que se perdonan entre relojes del mismo equipo


def _de_tipo(orden: list[Evento], *tipos: str) -> list[Evento]:
    return [e for e in orden if e.tipo in tipos]


def misma_peticion(orden: list[Evento]) -> Iterator[Relacion]:
    """Une lo que vieron el navegador, la red y el servidor de una misma petición."""
    servidor = _de_tipo(orden, "http.servidor")
    por_id = {(s.datos.get("peticion"), s.datos["metodo"], s.datos["ruta"]): s for s in servidor}
    por_forma = defaultdict(list)
    for s in servidor:
        por_forma[s.datos["metodo"], s.datos["ruta"], s.datos["estado"]].append(s)
    red = {(r.datos.get("peticion"), r.datos.get("metodo"), r.datos.get("ruta")): r
           for r in _de_tipo(orden, "red.conversacion")}
    for c in _de_tipo(orden, "http.cliente"):
        clave = (c.datos.get("peticion"), c.datos["metodo"], c.datos["ruta"])
        if clave[0]:
            tramo = [e for e in (c, red.get(clave), por_id.get(clave)) if e]
            for a, b in zip(tramo, tramo[1:], strict=False):
                yield Relacion(a.id, b.id, "misma-peticion", Nivel.MECANISMO,
                               f"Los dos registros llevan el identificador {clave[0]}, el mismo método y la misma ruta.")
            continue
        parecidas = [s for s in por_forma[c.datos["metodo"], c.datos["ruta"], c.datos["estado"]]
                     if abs(s.ts - c.ts) <= 2 + c.precision + s.precision]
        if len(parecidas) == 1:
            yield Relacion(c.id, parecidas[0].id, "peticion-parecida", Nivel.IDENTIFICADOR,
                           "Misma ruta, método y respuesta, y es la única candidata en dos segundos.")


def misma_conversacion(orden: list[Evento]) -> Iterator[Relacion]:
    """El puerto del cliente identifica una conexión mientras está abierta."""
    por_puerto = defaultdict(list)
    for r in _de_tipo(orden, "red.conversacion"):
        por_puerto[r.datos.get("puerto_cliente")].append(r)
    for s in _de_tipo(orden, "http.servidor"):
        for r in por_puerto.get(s.datos.get("puerto_cliente"), ()):
            if r.ts <= s.fin + HOLGURA and r.fin >= s.ts - HOLGURA:
                yield Relacion(r.id, s.id, "misma-conexion", Nivel.IDENTIFICADOR,
                               f"La conexión salió del puerto {s.datos['puerto_cliente']} y estaba abierta en ese momento.")


def mismo_hilo(orden: list[Evento]) -> Iterator[Relacion]:
    """Lo que un hilo hace mientras atiende una petición pertenece a esa petición."""
    por_hilo = defaultdict(list)
    for s in _de_tipo(orden, "http.servidor"):
        if s.datos.get("hilo"):
            por_hilo[s.datos["pid"], s.datos["hilo"]].append(s)
    for e in orden:
        if e.capa not in (Capa.IDENTIDAD, Capa.SISTEMA):
            continue
        for s in por_hilo.get((e.datos.get("pid"), e.datos.get("hilo")), ()):
            if s.ts - HOLGURA <= e.ts <= s.fin + HOLGURA:
                yield Relacion(s.id, e.id, "mismo-hilo", Nivel.MECANISMO,
                               f"Lo hizo el hilo {e.datos['hilo']} del proceso {e.datos['pid']} mientras atendía la petición.")


def misma_sesion(orden: list[Evento]) -> Iterator[Relacion]:
    """Una sesión une su apertura con cada petición que la usa."""
    ultimo: dict[str, Evento] = {}
    for c in _de_tipo(orden, "http.cliente"):
        usada, nueva = c.datos.get("sesion"), c.datos.get("sesion_nueva")
        if usada in ultimo:
            yield Relacion(ultimo[usada].id, c.id, "misma-sesion", Nivel.IDENTIFICADOR,
                           "Las dos peticiones usan la misma sesión.")
        for s in (usada, nueva):
            if s:
                ultimo[s] = c
    cambios = defaultdict(list)
    for e in orden:
        if e.capa == Capa.IDENTIDAD and e.datos.get("sesion"):
            cambios[e.datos["sesion"]].append(e)
        elif e.tipo == "http.servidor":
            for cambio in cambios.get(e.datos.get("sesion"), ()):
                yield Relacion(cambio.id, e.id, "sesion-usada", Nivel.IDENTIFICADOR,
                               f"La petición usa la sesión {e.datos['sesion']}, la misma de ese registro.")


def identidad_afectada(orden: list[Evento]) -> Iterator[Relacion]:
    """Un cambio de rol importa para todo lo que esa persona pida después."""
    cambios = defaultdict(list)
    for e in orden:
        if e.tipo == "rol.cambiado":
            cambios[e.datos["usuario"]].append(e)
        elif e.tipo == "http.servidor":
            for cambio in cambios.get(e.datos.get("usuario"), ()):
                yield Relacion(cambio.id, e.id, "identidad-afectada", Nivel.IDENTIFICADOR,
                               f"El cambio de rol afecta a {e.datos['usuario']}, que hace esta petición después.")


def proceso_padre(orden: list[Evento]) -> Iterator[Relacion]:
    """El sistema operativo anota qué proceso creó a cuál."""
    vivos: dict[int, Evento] = {}
    for e in _de_tipo(orden, "proceso.inicio"):
        padre = vivos.get(e.datos.get("ppid"))
        if padre:
            yield Relacion(padre.id, e.id, "proceso-padre", Nivel.MECANISMO,
                           f"El proceso {padre.datos['pid']} creó al proceso {e.datos['pid']}.")
        if e.datos.get("creado_pid", e.datos.get("pid")):
            vivos[e.datos.get("creado_pid", e.datos.get("pid"))] = e


def cercania(orden: list[Evento], explicados: set[str], ventana: float) -> Iterator[Relacion]:
    """Último recurso: la petición anterior más próxima. Estar cerca no prueba nada, y así queda anotado."""
    servidor = _de_tipo(orden, "http.servidor")
    horas = [s.ts for s in servidor]
    for e in orden:
        if e.capa != Capa.SISTEMA or e.id in explicados:
            continue
        i = bisect_right(horas, e.ts) - 1
        if i >= 0 and e.ts - horas[i] <= ventana:
            distancia = e.ts - horas[i]
            duda = " El orden es dudoso." if distancia <= e.precision + servidor[i].precision else ""
            yield Relacion(servidor[i].id, e.id, "cercania", Nivel.TEMPORAL,
                           f"Solo se sabe que ocurrió {distancia * 1000:.0f} ms después.{duda}")


REGLAS = (misma_peticion, misma_conversacion, mismo_hilo, misma_sesion, identidad_afectada, proceso_padre)


def relacionar(eventos: list[Evento], ventana: float = 1.0) -> list[Relacion]:
    """Aplica todas las reglas y conserva, para cada par de eventos, la relación más fuerte."""
    orden = sorted(eventos, key=lambda e: (e.ts, e.id))
    mejores: dict[tuple[str, str], Relacion] = {}
    for regla in REGLAS:
        for r in regla(orden):
            par = (r.origen, r.destino)
            if par not in mejores or r.nivel > mejores[par].nivel:
                mejores[par] = r
    explicados = {destino for _, destino in mejores}
    for r in cercania(orden, explicados, ventana):
        mejores[r.origen, r.destino] = r
    return list(mejores.values())
