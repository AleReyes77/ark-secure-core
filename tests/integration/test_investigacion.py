"""Una investigación completa: incidente real en el laboratorio, experimento, corrección e informe."""
import os
import subprocess
import sys

import pytest

from ark.configuracion import RAIZ
from ark.replay.scenarios import cargar
from ark.replay.snapshots import aislamiento, ejecutar
from ark.replay.validation import Experimento, observar
from ark.reporting.report import markdown
from ark.servicio import NoPermitido


@pytest.fixture
def caso(ark):
    return ark, ark.demostracion("prueba")["id"]


def test_de_la_evidencia_a_la_causa(caso, tmp_path):
    ark, clave = caso
    d = ark.completo(clave)
    h, = d["hallazgos"]
    assert (h["regla"], h["estado"]) == ("privilegio-obsoleto", "confirmado en laboratorio")
    x, = d["experimentos"]
    assert x["minima"] == ["p1", "p2", "p4", "p6"]
    assert {i["paso"] for i in x["intervenciones"] if i["veredicto"] == "irrelevante"} == {"p3", "p5"}
    assert x["correccion"]["elimina"] and x["correccion"]["conserva"]
    texto = markdown(d, ark.verificar(clave))
    for parte in ("Qué se observó", "Qué se descartó", "Cómo reproducirlo", "Qué no se pudo saber"):
        assert parte in texto
    prueba = tmp_path / "test_generado.py"
    prueba.write_text(ark.regresion(clave, "rol-obsoleto"))
    corre = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(prueba)]
    assert subprocess.run(corre, cwd=RAIZ, env={**os.environ, "PYTHONPATH": str(RAIZ)}).returncode == 0
    vieja = {**os.environ, "PYTHONPATH": str(RAIZ), "ARK_VARIANTE": "vulnerable"}
    assert subprocess.run(corre, cwd=RAIZ, env=vieja, capture_output=True).returncode == 1


def test_la_evidencia_alterada_se_detecta(caso):
    ark, clave = caso
    assert ark.verificar(clave)["integra"]
    huella = ark.completo(clave)["evidencias"][0]["huella"]
    archivo = ark.boveda.raiz / huella[:2] / huella
    archivo.chmod(0o600)
    archivo.write_bytes(b"otra cosa")
    assert not ark.verificar(clave)["integra"]


def test_un_caso_pasivo_no_experimenta(ark):
    pasivo = ark.crear_caso("Revisión: sólo mirar", "prueba")["id"]
    assert pasivo.startswith("revision-solo-mirar-")
    with pytest.raises(NoPermitido):
        ark.experimentar(pasivo, "rol-obsoleto", "prueba")
    with pytest.raises(NoPermitido):
        ark.crear_caso("Sin permiso", "prueba", activo=True)


def test_dos_caminos_al_mismo_fallo():
    x = Experimento(cargar("doble-entrada")).correr()
    veredictos = {i["paso"]: i["veredicto"] for i in x["intervenciones"] if i["paso"]}
    assert veredictos == {"p1": "redundante", "p2": "redundante", "p3": "irrelevante", "p4": "necesaria"}


def test_el_uso_normal_no_produce_hallazgos():
    x = Experimento(cargar("uso-legitimo"), veces=3).correr()
    assert (x["estado"], x["minima"]) == ("no reproducido", [])


@pytest.mark.skipif(aislamiento() != "celda", reason="Aquí no se puede usar bubblewrap")
def test_la_celda_captura_su_red_y_no_sale_a_internet():
    pasos = cargar("documento-ajeno")["pasos"]
    evidencias = ejecutar(pasos, con_red=True)
    vistas = {e.datos.get("peticion") for e in observar(evidencias) if e.tipo == "red.conversacion"}
    assert {f"ark-{p['id']}" for p in pasos} <= vistas
    from ark.replay.snapshots import _bwrap
    salir = "import socket; socket.create_connection(('1.1.1.1', 53), 2)"
    r = subprocess.run([*_bwrap("/tmp"), "/usr/bin/python3", "-c", salir], capture_output=True, text=True)
    assert r.returncode != 0 and "unreachable" in r.stderr
