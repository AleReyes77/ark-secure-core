"""La línea de comandos: `ark demostracion`, `ark importar`, `ark experimentar`, `ark informe`…"""
import argparse
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def _servicio():
    """Se importa aquí y no arriba, para que `ark enviar` funcione en un teléfono sin las bibliotecas pesadas."""
    from ark.servicio import Servicio
    return Servicio()


def servir(a: argparse.Namespace) -> None:
    import uvicorn

    from ark import configuracion as cfg
    from ark.api.app import PANEL, crear_app
    if not PANEL.is_dir():
        print("Aviso: falta compilar el panel. Entra en apps/dashboard y ejecuta: npm ci && npm run build", file=sys.stderr)
    app = crear_app()
    # La llave va después de «#»: el navegador nunca envía esa parte al servidor ni la guarda en registros.
    print(f"Ark Secure Core: http://127.0.0.1:{a.puerto}/#llave={cfg.secreto('operador')}", flush=True)
    uvicorn.run(app, host=a.anfitrion, port=a.puerto, log_level="warning", server_header=False)


def demostracion(a: argparse.Namespace) -> None:
    caso = _servicio().demostracion(a.actor)
    print(f"Caso {caso['id']} listo. Míralo con: ark informe {caso['id']}")


def casos(a: argparse.Namespace) -> None:
    for c in _servicio().casos():
        print(f"{c['id']}\t{'activo' if c['alcance']['activo'] else 'pasivo'}\t{c['nombre']}")


def nuevo(a: argparse.Namespace) -> None:
    print(_servicio().crear_caso(a.nombre, a.actor, activo=a.activo, autoriza=a.autoriza, publicos=a.publico)["id"])


def importar(a: argparse.Namespace) -> None:
    ark = _servicio()
    for archivo in a.archivos:
        r = ark.importar(a.caso, archivo.name, archivo.read_bytes(), a.actor, a.tipo, str(archivo.resolve()))
        print(f"{archivo.name}: {'ya estaba' if r['repetida'] else str(r['eventos']) + ' eventos'} ({r['tipo']}, {r['huella'][:12]})")
    print("Análisis: {eventos} eventos, {relaciones} relaciones, {hallazgos} hallazgos".format(**ark.analizar(a.caso, a.actor)))


def linux(a: argparse.Namespace) -> None:
    from ark.collectors.linux import fotografiar
    ark = _servicio()
    ark.importar(a.caso, "linux.json", fotografiar(a.raiz), a.actor, "linux", f"fotografía de {a.raiz}")
    ark.analizar(a.caso, a.actor)
    for h in ark.completo(a.caso)["hallazgos"]:
        print(f"[{h['estado']}] {h['titulo']}")


def experimentar(a: argparse.Namespace) -> None:
    r = _servicio().experimentar(a.caso, a.escenario, a.actor, a.veces)
    print(f"{r['titulo']}: {r['estado']} ({r['celdas']} celdas, {r['segundos']} s, aislamiento: {r['aislamiento']})")
    for i in r["intervenciones"]:
        print(f"  {i['aciertos']}/{i['total']}  {i['veredicto']:<15} {i['texto']}")


def informe(a: argparse.Namespace) -> None:
    from ark.reporting.report import markdown
    ark = _servicio()
    datos, integridad = ark.completo(a.caso), ark.verificar(a.caso)
    print(json.dumps({**datos, "integridad": integridad}, ensure_ascii=False, indent=2) if a.json else markdown(datos, integridad))


def regresion(a: argparse.Namespace) -> None:
    print(_servicio().regresion(a.caso, a.escenario), end="")


def verificar(a: argparse.Namespace) -> None:
    r = _servicio().verificar(a.caso)
    print(f"{'Íntegro' if r['integra'] else 'ALTERADO'}: {r['registros']} registros, sello {r['sello']}")
    if not r["integra"]:
        sys.exit(f"Evidencias alteradas: {r['alteradas'] or 'ninguna'}. Primer registro roto: {r['cadena_rota']}")


def medir(a: argparse.Namespace) -> None:
    from ark.research.metrics import medir as calcular
    print(json.dumps(calcular(), ensure_ascii=False, indent=2))


def enviar(a: argparse.Namespace) -> None:
    """Manda una evidencia a otro Ark. Solo usa la biblioteca estándar, así que sirve en Termux."""
    sitio = urllib.parse.urlsplit(a.servidor)
    if sitio.scheme != "https" and sitio.hostname not in ("127.0.0.1", "localhost"):
        sys.exit("Fuera de este equipo solo se envía por https: la llave viajaría a la vista.")
    llave = os.environ.get("ARK_LLAVE") or getpass.getpass("Llave de operador: ")
    destino = f"{a.servidor.rstrip('/')}/api/casos/{urllib.parse.quote(a.caso)}/evidencias?nombre={urllib.parse.quote(a.archivo.name)}"
    pedido = urllib.request.Request(destino, a.archivo.read_bytes(), {"Authorization": f"Bearer {llave}"}, method="POST")
    try:
        with urllib.request.urlopen(pedido, timeout=60) as r:
            print(r.read().decode())
    except urllib.error.HTTPError as e:
        sys.exit(f"El servidor respondió {e.code}: {e.read().decode()[:300]}")


def argumentos() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ark", description="Reconstruye, comprueba y explica fallos de seguridad entre capas.")
    p.add_argument("--actor", default=os.environ.get("USER", "operador"), help="nombre que queda en la bitácora")
    s = p.add_subparsers(required=True, metavar="orden")

    def orden(funcion, ayuda: str, *campos: tuple) -> None:
        q = s.add_parser(funcion.__name__, help=ayuda)
        q.set_defaults(hacer=funcion)
        for nombres, opciones in campos:
            q.add_argument(*nombres.split(), **opciones)

    caso, escenario = ("caso", {}), ("escenario", {})
    orden(servir, "abre el panel web", ("--puerto", {"type": int, "default": 5620}), ("--anfitrion", {"default": "127.0.0.1"}))
    orden(demostracion, "provoca e investiga un incidente de laboratorio")
    orden(casos, "lista los casos")
    orden(nuevo, "crea un caso", ("nombre", {}), ("--activo", {"action": "store_true"}), ("--autoriza", {"default": ""}),
          ("--publico", {"action": "append", "help": "ruta que cualquiera puede leer; se puede repetir"}))
    orden(importar, "añade evidencias y analiza", caso, ("archivos", {"type": Path, "nargs": "+"}), ("--tipo", {}))
    orden(linux, "fotografía la configuración de Linux", caso, ("--raiz", {"type": Path, "default": Path("/")}))
    orden(experimentar, "repite un escenario y busca su causa", caso, escenario, ("--veces", {"type": int, "default": 5}))
    orden(informe, "escribe el informe", caso, ("--json", {"action": "store_true"}))
    orden(regresion, "escribe la prueba que vigila el fallo", caso, escenario)
    orden(verificar, "comprueba que nada fue alterado", caso)
    orden(medir, "mide el motor contra causas conocidas")
    orden(enviar, "manda una evidencia a otro Ark", caso, ("archivo", {"type": Path}), ("--servidor", {"required": True}))
    return p


def main() -> None:
    a = argumentos().parse_args()
    try:
        a.hacer(a)
    except (ValueError, OSError) as e:
        sys.exit(f"Error: {e}")
    except Exception as e:
        if type(e).__name__ in ("NoPermitido", "NoExiste", "EvidenciaAlterada"):
            sys.exit(f"Error: {e}")
        raise


if __name__ == "__main__":
    main()
