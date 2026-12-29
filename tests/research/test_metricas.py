"""El motor frente a causas conocidas. Si estos números bajan, el motor empeoró."""
from ark.research.metrics import medir


def test_el_experimento_supera_a_la_correlacion():
    r = medir(veces=3)
    m = r["metodos"]
    assert m["experimento"]["precision"] == m["experimento"]["recall"] == 1.0
    assert m["experimento"]["precision"] > m["datos"]["precision"] > m["cercania"]["precision"]
    assert r["huecos"][0] == r["huecos"][1] and r["repetibles"][0] == r["repetibles"][1]
