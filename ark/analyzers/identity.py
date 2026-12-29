"""Reconstruye quién era cada quien en cada momento y busca permisos que sobreviven a su retiro."""
from ark.core.event_model import Capa, Evento, Hallazgo


def mapa(orden: list[Evento]) -> dict:
    """Estado final de personas y sesiones, con la historia de cada rol."""
    personas: dict[str, dict] = {}
    sesiones: dict[str, dict] = {}
    for e in orden:
        d = e.datos
        if e.tipo == "sesion.abierta":
            persona = personas.setdefault(d["usuario"], {"rol": d["rol"], "historia": [], "recursos": []})
            persona["rol"] = d["rol"]
            sesiones[d["sesion"]] = {"usuario": d["usuario"], "rol": d["rol"], "desde": e.ts, "hasta": None, "peticiones": 0}
        elif e.tipo == "rol.cambiado":
            persona = personas.setdefault(d["usuario"], {"rol": d["antes"], "historia": [], "recursos": []})
            persona["rol"] = d["despues"]
            persona["historia"].append({"ts": e.ts, "antes": d["antes"], "despues": d["despues"], "por": d.get("por")})
        elif e.tipo == "sesion.cerrada" and d.get("sesion") in sesiones:
            sesiones[d["sesion"]]["hasta"] = e.ts
        elif e.tipo == "http.servidor" and d.get("sesion") in sesiones:
            sesiones[d["sesion"]]["peticiones"] += 1
            recursos = personas[sesiones[d["sesion"]]["usuario"]]["recursos"]
            if d["estado"] == 200 and d["ruta"] not in recursos:
                recursos.append(d["ruta"])
    for s in sesiones.values():
        asignado = personas[s["usuario"]]["rol"]
        s["estado"] = "cerrada" if s["hasta"] else "vigente" if s["rol"] == asignado else "con un rol retirado"
    return {"personas": personas, "sesiones": sesiones}


def analizar(orden: list[Evento], alcance: dict) -> list[Hallazgo]:
    asignado: dict[str, Evento] = {}
    cerradas: dict[str, Evento] = {}
    acciones: dict[tuple, list[Evento]] = {}
    for e in orden:
        if e.capa == Capa.SISTEMA and e.datos.get("hilo"):
            acciones.setdefault((e.datos["pid"], e.datos["hilo"]), []).append(e)
    hallazgos = []
    for e in orden:
        d = e.datos
        if e.tipo == "rol.cambiado":
            asignado[d["usuario"]] = e
        elif e.tipo == "sesion.cerrada" and d.get("sesion"):
            cerradas[d["sesion"]] = e
        elif e.tipo == "http.servidor" and d["estado"] < 400:
            cambio, cierre = asignado.get(d.get("usuario")), cerradas.get(d.get("sesion"))
            efectos = [a for a in acciones.get((d.get("pid"), d.get("hilo")), ()) if e.ts <= a.ts <= e.fin]
            if cambio and d.get("rol") == cambio.datos["antes"] and d.get("exige") == d["rol"]:
                que = f" y el sistema ejecutó {efectos[0].datos.get('programa', 'una acción')}" if efectos else ""
                hallazgos.append(Hallazgo(
                    "privilegio-obsoleto", f"La cuenta {d['usuario']} conserva un permiso que ya le quitaron",
                    f"{d['usuario']}|{d['metodo']}|{d['ruta']}", [cambio.id, e.id, *(a.id for a in efectos)],
                    f"A {d['usuario']} le quitaron el rol {d['rol']}, pero su sesión lo siguió usando en {d['ruta']}{que}.",
                    "Consultar el rol vigente en cada petición, o cerrar las sesiones abiertas al cambiar un rol."))
            if cierre:
                hallazgos.append(Hallazgo(
                    "sesion-revocada", f"La sesión de {d.get('usuario')} sigue abierta después de salir",
                    f"{d.get('usuario')}|{d['metodo']}|{d['ruta']}", [cierre.id, e.id],
                    f"La sesión se cerró, pero el servidor todavía aceptó {d['ruta']} con ella.",
                    "Borrar la sesión en el servidor al salir, no solo la cookie del navegador."))
    return hallazgos
