"""El núcleo: horas, secretos, bóveda, cadena de la bitácora y tipos de evidencia."""
from datetime import UTC, datetime, timedelta, timezone

import pytest

from ark.core.evidence import INICIO, Boveda, EvidenciaAlterada, cadena_rota, sellar
from ark.core.normalization import Ocultador, a_epoca, desfase

INSTANTE = datetime(2026, 12, 29, 15, 30, 0, tzinfo=UTC).timestamp()


@pytest.mark.parametrize("texto", [
    INSTANTE, INSTANTE * 1000, str(INSTANTE), "2026-12-29T15:30:00Z", "2026-12-29T09:30:00-06:00", "29/Dec/2026:09:30:00 -0600"])
def test_todas_las_horas_llegan_al_mismo_instante(texto):
    assert a_epoca(texto) == INSTANTE


def test_burp_usa_la_zona_indicada_porque_cst_es_ambiguo():
    assert a_epoca("Tue Dec 29 09:30:00 CST 2026", timezone(timedelta(hours=-6))) == INSTANTE


def test_una_fecha_absurda_se_rechaza():
    with pytest.raises(ValueError, match="No entiendo"):
        a_epoca("ayer por la tarde")


def test_el_desfase_ignora_una_medida_rara():
    assert desfase([(1, 3), (5, 7), (9, 11), (10, 500)]) == 2


def test_un_secreto_se_reconoce_pero_no_se_lee():
    uno, otro = Ocultador("a"), Ocultador("b")
    assert uno.huella("galleta") == uno.huella("galleta") != uno.huella("otra")
    assert "galleta" not in uno.huella("galleta")
    assert uno.huella("galleta") != otro.huella("galleta")


def test_se_tapan_los_secretos_en_rutas_y_textos():
    o = Ocultador("a")
    assert o.ruta("https://x.test/buscar?q=pan&token=abc123") == "/buscar?q=pan&token=[oculto]"
    limpio = o.texto("curl -H 'Authorization: Bearer abcdefghijk' --password=hola123")
    assert "abcdefghijk" not in limpio and "hola123" not in limpio


def test_la_boveda_descubre_un_cambio(tmp_path):
    boveda = Boveda(tmp_path / "b")
    clave = boveda.guardar(b"original")
    assert boveda.leer(clave) == b"original" and boveda.guardar(b"original") == clave
    archivo = tmp_path / "b" / clave[:2] / clave
    archivo.chmod(0o600)
    archivo.write_bytes(b"alterado")
    assert not boveda.intacta(clave)
    with pytest.raises(EvidenciaAlterada):
        boveda.leer(clave)


def test_la_cadena_delata_cambios_y_registros_borrados():
    cadena, anterior = [], INICIO
    for n in range(4):
        fila = {"caso": "c", "ts": n, "actor": "yo", "accion": "mirar", "detalle": {"n": n}, "anterior": anterior}
        fila["huella"] = anterior = sellar(anterior, fila)
        cadena.append(fila)
    assert cadena_rota(cadena) is None
    assert cadena_rota([*cadena[:1], {**cadena[1], "actor": "otra persona"}, *cadena[2:]]) == 1
    assert cadena_rota([cadena[0], cadena[2], cadena[3]]) == 1
