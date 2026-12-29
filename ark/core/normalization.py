"""Convierte horas de distintos formatos a una sola escala y oculta secretos sin perder el vínculo."""
import hashlib
import hmac
import re
from datetime import UTC, datetime, tzinfo
from statistics import median
from urllib.parse import parse_qsl, urlencode, urlsplit

FORMATOS = ("%d/%b/%Y:%H:%M:%S %z", "%a %b %d %H:%M:%S %Y")
DELICADO = re.compile(r"pass|clave|token|secret|session|sesion|auth|key|code|otp|jwt", re.I)
EN_TEXTO = (
    (re.compile(r"(?i)(bearer|basic)\s+[\w.~+/=-]{8,}"), r"\1 [oculto]"),
    (re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]*"), "[jwt oculto]"),
    (re.compile(r"(?i)((?:pass(?:word)?|clave|token|secret|api[_-]?key)\s*[=: ]\s*)[^\s&,;\"']+"), r"\1[oculto]"),
)


def a_epoca(valor: str | int | float, zona: tzinfo = UTC) -> float:
    """Segundos desde 1970 en UTC. Acepta segundos, milisegundos, ISO 8601, Apache y Burp."""
    try:
        numero = float(valor)
        return numero / 1000 if numero > 1e11 else numero
    except ValueError:
        texto = str(valor).strip()
    try:
        fecha = datetime.fromisoformat(texto)
    except ValueError:
        # Burp escribe «CST», que puede ser cuatro zonas distintas: se quita y manda la zona indicada.
        texto = re.sub(r" [A-Z]{2,5} (\d{4})$", r" \1", texto)
        for formato in FORMATOS:
            try:
                fecha = datetime.strptime(texto, formato)
                break
            except ValueError:
                continue
        else:
            raise ValueError(f"No entiendo esta fecha: {valor!r}") from None
    return (fecha if fecha.tzinfo else fecha.replace(tzinfo=zona)).timestamp()


def desfase(pares: list[tuple[float, float]]) -> float:
    """Cuánto adelanta el reloj B al A, con pares de horas del mismo hecho. La mediana ignora rarezas."""
    return median(b - a for a, b in pares) if pares else 0.0


class Ocultador:
    """Cambia cada secreto por una huella con clave: iguales siguen siendo iguales, pero no se leen."""

    def __init__(self, clave: str):
        self._clave = clave.encode()

    def huella(self, secreto: str | None) -> str | None:
        if not secreto:
            return None
        return "s-" + hmac.new(self._clave, secreto.encode(), hashlib.sha256).hexdigest()[:12]

    def ruta(self, url: str) -> str:
        """Deja la ruta y los nombres de los parámetros; tapa los valores delicados."""
        partes = urlsplit(url)
        consulta = [(k, "[oculto]" if DELICADO.search(k) else v) for k, v in parse_qsl(partes.query)]
        return partes.path + ("?" + urlencode(consulta, safe="[]") if consulta else "")

    @staticmethod
    def texto(valor: str) -> str:
        for patron, cambio in EN_TEXTO:
            valor = patron.sub(cambio, valor)
        return valor
