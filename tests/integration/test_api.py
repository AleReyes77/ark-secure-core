"""La API por fuera: llaves, permisos, cabeceras y límites."""
import json

import pytest
from fastapi.testclient import TestClient

from ark import configuracion
from ark.api.app import crear_app

LLAVES = {"operador": "llave-o", "lector": "llave-l"}
OPERADOR, LECTOR = ({"Authorization": f"Bearer {v}"} for v in LLAVES.values())


@pytest.fixture
def web(ark):
    return TestClient(crear_app(ark, LLAVES), base_url="http://127.0.0.1")


def test_sin_llave_no_se_entra(web):
    assert web.get("/api/salud").status_code == 200
    assert web.get("/api/inicio").status_code == 401
    assert web.get("/api/inicio", headers={"Authorization": "Bearer ñandú".encode()}).status_code == 401
    assert web.get("/api/inicio", headers=LECTOR).json()["rol"] == "lector"


def test_el_lector_no_cambia_nada(web):
    assert web.post("/api/casos", json={"nombre": "x"}, headers=LECTOR).status_code == 403
    assert web.post("/api/demostracion", headers=LECTOR).status_code == 403


def test_otro_nombre_de_servidor_se_rechaza(web):
    assert web.get("/api/salud", headers={"Host": "malo.example"}).status_code == 400


def test_cabeceras_de_proteccion(web):
    r = web.get("/api/salud")
    assert "default-src 'none'" in r.headers["content-security-policy"] and r.headers["x-content-type-options"] == "nosniff"


def test_importar_ver_e_informar(web):
    caso = web.post("/api/casos", json={"nombre": "Prueba <b>"}, headers=OPERADOR).json()["id"]
    linea = {"tipo": "http.servidor", "ts": 1, "fin": 2, "metodo": "GET", "ruta": "/a", "estado": 200, "usuario": "<script>"}
    donde = f"/api/casos/{caso}/evidencias?nombre=../../app.jsonl"
    r = web.post(donde, content=json.dumps(linea), headers=OPERADOR)
    assert r.status_code == 201 and r.json()["eventos"] == 1
    assert web.post(donde, content=json.dumps(linea), headers=OPERADOR).json()["repetida"]
    d = web.get(f"/api/casos/{caso}", headers=LECTOR).json()
    assert d["evidencias"][0]["nombre"] == "app.jsonl" and d["faltantes"]
    assert web.get(f"/api/casos/{caso}/integridad", headers=LECTOR).json()["integra"]
    assert "<script>" not in web.get(f"/api/casos/{caso}/informe", headers=LECTOR).text


def test_errores_claros(web, monkeypatch):
    assert web.get("/api/casos/nada", headers=LECTOR).status_code == 404
    caso = web.post("/api/casos", json={"nombre": "x"}, headers=OPERADOR).json()["id"]
    assert web.post(f"/api/casos/{caso}/evidencias?nombre=a.bin", content=b"??", headers=OPERADOR).status_code == 422
    assert web.post(f"/api/casos/{caso}/experimentos", json={"escenario": "rol-obsoleto"}, headers=OPERADOR).status_code == 403
    monkeypatch.setattr(configuracion, "MAX_EVIDENCIA", 10)
    assert web.post(f"/api/casos/{caso}/evidencias?nombre=a.har", content=b"x" * 50, headers=OPERADOR).status_code == 413
