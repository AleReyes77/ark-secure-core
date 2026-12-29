"""Piezas compartidas por las pruebas. Cada prueba guarda sus datos en una carpeta temporal propia."""
import pytest

from ark import configuracion
from ark.core.event_model import Capa, Evento


@pytest.fixture
def datos(tmp_path, monkeypatch):
    monkeypatch.setattr(configuracion, "DATOS", tmp_path)
    monkeypatch.delenv("ARK_DB", raising=False)
    return tmp_path


@pytest.fixture
def ark(datos):
    from ark.servicio import Servicio
    return Servicio()


@pytest.fixture
def evento():
    """Fabrica eventos cortos: evento("http.cliente", 1.0, metodo="GET")."""
    def crear(tipo: str, ts: float, evidencia: str = "a", **campos) -> Evento:
        capas = {"http": Capa.WEB, "red": Capa.RED, "sesion": Capa.IDENTIDAD, "rol": Capa.IDENTIDAD}
        return Evento.crear(capas.get(tipo.split(".")[0], Capa.SISTEMA), tipo, ts, tipo, evidencia, f"{tipo}{ts}", **campos)
    return crear
