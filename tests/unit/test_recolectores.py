"""Los recolectores: cada formato real termina en los mismos eventos y sin secretos a la vista."""
import base64
import json
import stat

import pytest

from ark.analyzers import analizar
from ark.collectors import TIPOS, adivinar
from ark.collectors.linux import fotografiar
from ark.configuracion import RAIZ
from ark.core.normalization import Ocultador


def leer(tipo, contenido):
    return TIPOS[tipo][1](contenido, "evidencia", Ocultador("prueba"))


def test_har_guarda_el_dueno_pero_no_la_cookie():
    har = {"log": {"entries": [{
        "startedDateTime": "2026-12-29T15:30:00Z", "time": 12,
        "request": {"method": "GET", "url": "https://x.test/doc/2", "headers": [{"name": "Cookie", "value": "tema=1; sid=SECRETO"}]},
        "response": {"status": 200, "headers": [], "content": {"text": '{"propietario": "beto", "texto": "privado"}'}}}]}}
    contenido = json.dumps(har).encode()
    assert adivinar("x.har", contenido) == "har"
    e, = leer("har", contenido)
    assert e.datos["dueno"] == "beto" and e.fin == pytest.approx(e.ts + 0.012)
    assert "SECRETO" not in str(e) and "privado" not in str(e)


def test_burp_se_lee_y_se_rechazan_las_entidades():
    pide = base64.b64encode(b"GET /doc/2 HTTP/1.1\r\nHost: x.test\r\nCookie: sid=abc\r\n\r\n").decode()
    responde = base64.b64encode(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{"owner": "beto"}').decode()
    xml = f"""<?xml version="1.0"?><!DOCTYPE items [<!ELEMENT items (item*)>]><items><item>
    <time>Tue Dec 29 09:30:00 CST 2026</time><url>https://x.test/doc/2</url><method>GET</method><status>200</status>
    <request base64="true">{pide}</request><response base64="true">{responde}</response></item></items>"""
    assert adivinar("historial", xml.encode()) == "burp"
    e, = leer("burp", xml.encode())
    assert (e.datos["dueno"], e.datos["ruta"], e.precision) == ("beto", "/doc/2", 1.0)
    with pytest.raises(ValueError, match="entidades"):
        leer("burp", b'<!DOCTYPE a [<!ENTITY b "c">]><items/>')


def test_registro_de_acceso_de_nginx():
    linea = b'10.0.0.5 - ana [29/Dec/2026:09:30:00 -0600] "GET /doc/2?token=abc HTTP/1.1" 200 512 "-" "Mozilla"\nbasura\n'
    assert adivinar("access.log", linea) == "acceso"
    e, = leer("acceso", linea)
    assert (e.datos["usuario"], e.datos["estado"], e.datos["ruta"]) == ("ana", 200, "/doc/2?token=[oculto]")


def test_auditd_junta_las_lineas_de_un_mismo_hecho():
    registro = b"""type=SYSCALL msg=audit(1798558200.123:77): syscall=59 success=yes ppid=10 pid=11 auid=1000 uid=33 exe="/usr/bin/tar"
type=EXECVE msg=audit(1798558200.123:77): argc=3 a0="tar" a1="-cf" a2=2F746D702F6D69206172636869766F
type=SYSCALL msg=audit(1798558201.000:78): syscall=59 success=yes ppid=11 pid=12 auid=1000 uid=33 exe="/usr/bin/gzip"
type=EXECVE msg=audit(1798558201.000:78): argc=1 a0="gzip"
"""
    assert adivinar("audit.log", registro) == "auditd"
    tar, gzip = leer("auditd", registro)
    assert (tar.datos["programa"], tar.datos["argumentos"], tar.datos["pid"]) == ("tar", "-cf /tmp/mi archivo", 11)
    assert gzip.datos["ppid"] == 11


def test_zeek_en_json():
    linea = {"ts": 1798558200.5, "id.orig_h": "10.0.0.5", "id.orig_p": 5000, "id.resp_h": "10.0.0.9", "id.resp_p": 443,
             "proto": "tcp", "duration": 2.0, "conn_state": "SF"}
    e, = leer("zeek", json.dumps(linea).encode())
    assert e.fin - e.ts == 2.0 and e.datos["respondio"]


def test_pcap_con_dns_http_y_tls(tmp_path):
    from scapy.layers.dns import DNS, DNSQR
    from scapy.layers.inet import IP, TCP, UDP
    from scapy.packet import Raw
    from scapy.utils import wrpcap
    nombre = b"banco.test"
    sni = b"\0\0" + (len(nombre) + 5).to_bytes(2) + (len(nombre) + 3).to_bytes(2) + b"\0" + len(nombre).to_bytes(2) + nombre
    cuerpo = b"\x03\x03" + bytes(32) + b"\0" + b"\0\x02\x13\x01" + b"\x01\0" + len(sni).to_bytes(2) + sni
    saludo = b"\x16\x03\x01" + (len(cuerpo) + 4).to_bytes(2) + b"\x01" + len(cuerpo).to_bytes(3) + cuerpo
    ip = IP(src="10.0.0.5", dst="10.0.0.9")
    paquetes = [ip / UDP(sport=5353, dport=53) / DNS(qd=DNSQR(qname="banco.test")),
                ip / TCP(sport=4000, dport=80, flags="S"),
                ip / TCP(sport=4000, dport=80, flags="PA") / Raw(b"GET /doc HTTP/1.1\r\nCookie: sid=SECRETO\r\n\r\n"),
                ip / TCP(sport=4001, dport=443, flags="PA") / Raw(saludo)]
    wrpcap(str(tmp_path / "a.pcap"), paquetes)
    eventos = leer("pcap", (tmp_path / "a.pcap").read_bytes())
    assert {e.datos.get("nombre") or e.datos.get("sitio") or e.datos.get("ruta") for e in eventos} >= {"banco.test", "/doc"}
    assert "SECRETO" not in str(eventos)
    assert "credencial-en-claro" in {h.regla for h in analizar(eventos, {})}


def test_la_foto_de_linux_encuentra_los_caminos_a_root(tmp_path):
    for origen in (RAIZ / "labs/linux/etc").rglob("*"):
        if origen.is_file():
            destino = tmp_path / "etc" / origen.relative_to(RAIZ / "labs/linux/etc")
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(origen.read_bytes())
    programas = tmp_path / "usr/bin"
    programas.mkdir(parents=True)
    (programas / "find").touch()
    (programas / "find").chmod(0o755 | stat.S_ISUID)
    programas.chmod(0o777)
    eventos = leer("linux", fotografiar(tmp_path))
    hallazgos = analizar(eventos, {})
    assert {h.estado for h in hallazgos} == {"observado"}
    titulos = " / ".join(h.titulo for h in hallazgos)
    for parte in ("respaldo puede llegar a root por uid 0", "beto puede llegar a root por grupo docker", "por sudo",
                  "SSH permite PermitRootLogin", "Cualquiera puede escribir en /usr/bin"):
        assert parte in titulos


def test_red_rara_y_red_normal(evento):
    base = {"cliente": "10.0.0.5", "servidor": "10.0.0.9", "puerto_servidor": 443, "respondio": True}
    faro = [evento("red.conversacion", 60.0 * i, **base) for i in range(8)]
    persona = [evento("red.conversacion", t, **base) for t in (0, 4, 90, 95, 300, 301, 700, 1500)]
    barrido = [evento("red.conversacion", i, **{**base, "puerto_servidor": i, "respondio": False}) for i in range(1, 20)]
    assert [h.regla for h in analizar(faro, {})] == ["contacto-periodico"]
    assert analizar(persona, {}) == []
    assert "barrido-de-puertos" in {h.regla for h in analizar(barrido, {})}
