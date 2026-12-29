"""El idioma común de Ark: todo lo observado es un Evento y todo vínculo es una Relacion."""
import hashlib
from dataclasses import asdict, dataclass, field
from enum import IntEnum, StrEnum


class Capa(StrEnum):
    WEB = "web"
    RED = "red"
    IDENTIDAD = "identidad"
    SISTEMA = "sistema"


class Nivel(IntEnum):
    """Qué tan probada está una relación. Solo DEMOSTRADA permite hablar de causa."""
    REFUTADA = 0
    TEMPORAL = 1
    IDENTIFICADOR = 2
    MECANISMO = 3
    DEMOSTRADA = 4


# Atributos que no cambian al repetir la misma acción. Con ellos se reconoce un evento entre dos ensayos.
ESTABLES = {
    "http.cliente": ("identidad", "metodo", "ruta", "estado"),
    "http.servidor": ("usuario", "metodo", "ruta", "estado"),
    "sesion.abierta": ("usuario", "rol"),
    "sesion.cerrada": ("usuario",),
    "rol.cambiado": ("usuario", "antes", "despues"),
    "proceso.inicio": ("programa", "argumentos"),
    "archivo.escritura": ("ruta",),
    "red.conversacion": ("servidor", "protocolo"),
    "red.dns": ("nombre",),
}


def huella(texto: str | bytes) -> str:
    """SHA-256 en hexadecimal."""
    return hashlib.sha256(texto.encode() if isinstance(texto, str) else texto).hexdigest()


@dataclass(frozen=True, slots=True)
class Evento:
    id: str
    ts: float
    capa: Capa
    tipo: str
    resumen: str
    evidencia: str
    posicion: str
    precision: float = 0.001
    datos: dict = field(default_factory=dict)

    @classmethod
    def crear(cls, capa: Capa, tipo: str, ts: float, resumen: str, evidencia: str, posicion: str,
              precision: float = 0.001, **datos) -> "Evento":
        """El id sale de la evidencia: importar dos veces el mismo archivo no duplica eventos."""
        limpio = {k: v for k, v in datos.items() if v not in (None, "")}
        clave = huella(f"{evidencia}|{posicion}|{tipo}")[:16]
        return cls(clave, ts, capa, tipo, resumen, evidencia, str(posicion), precision, limpio)

    @property
    def fin(self) -> float:
        return self.datos.get("fin", self.ts)

    @property
    def firma(self) -> str:
        """Nombre del evento sin hora, proceso ni puerto: igual en todas las repeticiones."""
        valores = (str(self.datos.get(k, "")) for k in ESTABLES.get(self.tipo, ()))
        return "|".join((self.tipo, *valores))

    def a_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Relacion:
    origen: str
    destino: str
    regla: str
    nivel: Nivel
    porque: str

    def a_dict(self) -> dict:
        return {**asdict(self), "nivel": int(self.nivel)}


@dataclass(slots=True)
class Hallazgo:
    regla: str
    titulo: str
    clave: str
    eventos: list[str]
    explicacion: str
    recomendacion: str
    estado: str = "sospecha"
    faltante: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        return "h" + huella(f"{self.regla}|{self.clave}")[:12]

    def a_dict(self) -> dict:
        return {"id": self.id, **asdict(self)}
