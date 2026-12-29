"""El motor causal: reglas, cadenas, estadística y, sobre todo, cuándo debe callarse."""
from collections import Counter

import pytest

from ark.analyzers import analizar
from ark.core.causal_engine import cadena, cambio_de_firma, construir_grafo, faltantes, fisher, veredicto
from ark.core.correlation import relacionar
from ark.core.event_model import Nivel, Relacion


def test_la_misma_peticion_se_une_por_su_identificador(evento):
    pide = {"metodo": "GET", "ruta": "/a", "estado": 200}
    c = evento("http.cliente", 1.0, peticion="x1", **pide)
    s = evento("http.servidor", 1.01, "b", peticion="x1", **pide)
    ajena = evento("http.servidor", 1.02, "b", peticion="x1", metodo="GET", ruta="/otra", estado=200)
    r, = relacionar([c, s, ajena])
    assert (r.origen, r.destino, r.nivel) == (c.id, s.id, Nivel.MECANISMO)


def test_sin_identificador_solo_une_si_no_hay_dudas(evento):
    pide = {"metodo": "GET", "ruta": "/a", "estado": 200}
    c, s = evento("http.cliente", 1.0, **pide), evento("http.servidor", 1.1, "b", **pide)
    assert [r.nivel for r in relacionar([c, s])] == [Nivel.IDENTIFICADOR]
    assert relacionar([c, s, evento("http.servidor", 1.2, "b", **pide)]) == []


def test_estar_cerca_nunca_pasa_de_cercania(evento):
    s = evento("http.servidor", 1.0, metodo="GET", ruta="/a", estado=200, pid=7, hilo=1, fin=1.1)
    suyo = evento("proceso.inicio", 1.05, "b", pid=7, hilo=1, programa="tar")
    ajeno = evento("proceso.inicio", 1.06, "b", pid=7, hilo=2, programa="cron")
    niveles = {r.destino: r.nivel for r in relacionar([s, suyo, ajeno])}
    assert niveles == {suyo.id: Nivel.MECANISMO, ajeno.id: Nivel.TEMPORAL}


def test_una_cadena_vale_lo_que_su_eslabon_mas_debil():
    def une(a, b, n):
        return Relacion(a, b, "r", Nivel(n), "")
    grafo = construir_grafo([], [une("a", "b", 4), une("b", "fin", 2), une("a", "fin", 1), une("c", "fin", 1), une("fin", "a", 3)], [])
    assert cadena(grafo, "fin") == {"b": 2, "a": 2}


def test_fisher_coincide_con_valores_conocidos():
    assert fisher(5, 5, 0, 5) == pytest.approx(1 / 252)
    assert fisher(3, 3, 0, 3) == pytest.approx(1 / 20)
    assert fisher(5, 5, 5, 5) == 1


@pytest.mark.parametrize(("base", "con", "esperado"), [
    (5, 0, "necesaria"), (5, 5, "irrelevante"), (5, 2, "no concluyente"), (4, 0, "no reproducido"), (0, 0, "no reproducido")])
def test_veredictos(base, con, esperado):
    assert veredicto(base, 5, con, 5) == esperado


def test_con_dos_repeticiones_no_se_afirma_nada():
    assert veredicto(2, 2, 0, 2) == "no concluyente"


def test_una_tarea_periodica_no_se_atribuye_al_paso_que_se_quito():
    """Al quitar un paso puede haber menos latidos por azar: eso no prueba nada."""
    base = [Counter(latido=3)] * 5
    assert cambio_de_firma("latido", base, [Counter(latido=2)] * 5) is None
    assert cambio_de_firma("latido", base, [Counter(latido=3)] * 5) is Nivel.REFUTADA
    assert cambio_de_firma("latido", base, [Counter()] * 5) is Nivel.DEMOSTRADA
    assert cambio_de_firma("nunca", base, base) is None


def test_un_recurso_publico_no_es_un_hallazgo(evento):
    lee = evento("http.cliente", 1, metodo="GET", ruta="/doc/3", estado=200, identidad="ana", dueno="beto")
    assert analizar([lee], {"publicos": ["/doc/3"]}) == []
    dudoso, = analizar([lee], {"publicos": None})
    assert dudoso.estado == "sospecha" and dudoso.faltante


def test_el_motor_dice_lo_que_falta(evento):
    c = evento("http.cliente", 1, metodo="GET", ruta="/a", estado=200)
    temas = " ".join(f["tema"] for f in faltantes([c], [], {"publicos": None}))
    for falta in ("servidor", "red", "identidad", "sistema operativo", "públicos"):
        assert falta in temas
