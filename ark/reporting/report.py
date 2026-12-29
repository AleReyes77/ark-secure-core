"""Convierte un caso en un informe que separa lo observado, lo probado y lo que no se sabe."""
from datetime import UTC, datetime

NIVELES = {0: "refutada", 1: "solo cercanía", 2: "dato compartido", 3: "mecanismo registrado", 4: "demostrada en laboratorio"}


def _hora(ts: float) -> str:
    return datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def _celda(valor: object) -> str:
    """Los textos vienen de evidencias ajenas: se neutralizan para que no rompan la tabla ni metan HTML."""
    return str(valor).replace("&", "&amp;").replace("<", "&lt;").replace("|", "\\|").replace("\n", " ")


def _tabla(titulos: tuple[str, ...], filas: list[tuple]) -> list[str]:
    if not filas:
        return ["Nada que mostrar.", ""]
    return ["| " + " | ".join(titulos) + " |", "|" + " --- |" * len(titulos),
            *("| " + " | ".join(map(_celda, f)) + " |" for f in filas), ""]


def _hallazgo(h: dict, datos: dict) -> list[str]:
    eventos = {e["id"]: e for e in datos["eventos"]}
    prueba = next((x for x in reversed(datos["experimentos"]) if x["regla"] == h["regla"]), None)
    texto = [f"## {_celda(h['titulo'])}", "", f"**Estado:** {h['estado']}.", "", "### Qué se observó", "", _celda(h["explicacion"]), "",
             "### Qué lo respalda", ""]
    texto += _tabla(("Hora (UTC)", "Registro", "Evidencia", "Dónde"), [
        (_hora(eventos[i]["ts"]), eventos[i]["resumen"], eventos[i]["evidencia"][:12], eventos[i]["posicion"]) for i in h["eventos"]])
    if prueba:
        filas = [(i["texto"], f"{i['aciertos']} de {i['total']}", i["p"], i["veredicto"]) for i in prueba["intervenciones"]]
        texto += ["### Qué condiciones lo hicieron posible", "",
                  f"Sin cambiar nada, el efecto ocurrió {prueba['base']['aciertos']} de {prueba['base']['total']} veces. "
                  f"Después se cambió una sola cosa cada vez, con {prueba['celdas']} celdas nuevas en total:", ""]
        texto += _tabla(("Cambio", "El efecto ocurrió", "p de Fisher", "Resultado"), filas)
        pasos = {p["id"]: p["texto"] for p in prueba["pasos"]}
        descartadas = [i["texto"] for i in prueba["intervenciones"] if i["veredicto"] in ("irrelevante", "no lo evita")]
        texto += ["### Qué se descartó", "", ("; ".join(descartadas) + ": el efecto ocurre igual.") if descartadas else "Nada.", "",
                  "### Cómo reproducirlo", "", *(f"{n}. {_celda(pasos[p])}" for n, p in enumerate(prueba["minima"], 1)), "",
                  f"Se ejecuta con `ark experimentar CASO {prueba['escenario']}`. Aislamiento: {prueba['aislamiento']}. "
                  f"Estado inicial: `{prueba['estado_inicial'][:16]}`.", ""]
        if c := prueba["correccion"]:
            conserva = {True: f"y las {c['comprobados']} acciones legítimas siguen funcionando",
                        False: "pero rompe: " + ", ".join(c["fallas"]), None: "sin comprobar si rompe algo más"}[c["conserva"]]
            texto += ["### Cómo comprobar la corrección", "",
                      f"La versión corregida {'elimina' if c['elimina'] else 'NO elimina'} el efecto, {conserva}. "
                      f"`ark regresion CASO {prueba['escenario']}` escribe la prueba que lo vigila.", ""]
    else:
        texto += ["### Qué falta para confirmarlo", "",
                  "No hay ningún experimento: lo anterior es una sospecha apoyada en registros, no una causa demostrada.", ""]
    return texto + ["### Qué hacer", "", _celda(h["recomendacion"]), "", *(f"- {_celda(f)}" for f in h["faltante"]), ""]


def markdown(datos: dict, integridad: dict) -> str:
    caso, eventos = datos["caso"], {e["id"]: e["resumen"] for e in datos["eventos"]}
    nombres = eventos | {h["id"]: h["titulo"] for h in datos["hallazgos"]}
    cuenta = {n: sum(r["nivel"] == n for r in datos["relaciones"]) for n in NIVELES}
    texto = [f"# {_celda(caso['nombre'])}", "",
             f"Informe generado el {_hora(datetime.now(UTC).timestamp())} UTC por Ark Secure Core.", "",
             f"- Autoriza: {_celda(caso['alcance']['autoriza'] or 'nadie; caso pasivo')}", f"- Evidencias: {len(datos['evidencias'])}",
             f"- Eventos: {len(datos['eventos'])}", f"- Integridad: {'comprobada' if integridad['integra'] else 'FALLÓ'}",
             f"- Sello de la bitácora: `{integridad['sello']}`", ""]
    for h in datos["hallazgos"]:
        texto += _hallazgo(h, datos)
    texto += ["## Qué no se pudo saber", ""]
    texto += _tabla(("Falta", "Consecuencia", "Cómo resolverlo"), [
        (f["tema"], f["efecto"], f["remedio"]) for f in datos["faltantes"]])
    texto += ["## Relaciones entre eventos", "", "; ".join(f"{NIVELES[n]}: {cuenta[n]}" for n in sorted(NIVELES, reverse=True)) + ".", ""]
    texto += _tabla(("Certeza", "De", "A", "Por qué"), [
        (NIVELES[r["nivel"]], nombres.get(r["origen"]), nombres.get(r["destino"]), r["porque"])
        for r in sorted(datos["relaciones"], key=lambda r: -r["nivel"]) if r["regla"] != "respalda"][:200])
    texto += ["## Evidencias originales", ""]
    texto += _tabla(("Archivo", "Tipo", "Bytes", "SHA-256"), [
        (e["nombre"], e["tipo"], e["tamano"], e["huella"]) for e in datos["evidencias"]])
    texto += ["## Límites de este informe", "",
              "- «Demostrada en laboratorio» se refiere a la réplica: prueba cómo funciona el fallo, no quién actuó en el caso original.",
              "- El sello solo detecta cambios si se guarda una copia fuera de este equipo.", ""]
    return "\n".join(texto)
