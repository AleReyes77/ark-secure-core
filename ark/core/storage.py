"""El almacén: las mismas tablas en SQLite (un solo equipo) o en PostgreSQL (servidor)."""
import threading
import time

from sqlalchemy import JSON, Column, Float, Integer, MetaData, String, Table, UniqueConstraint, create_engine, delete, insert, select

from .evidence import INICIO, sellar

meta = MetaData()
casos = Table("casos", meta, Column("id", String(40), primary_key=True), Column("nombre", String(200)),
              Column("creado", Float), Column("alcance", JSON))
evidencias = Table("evidencias", meta, Column("caso", String(40), primary_key=True),
                   Column("huella", String(64), primary_key=True), Column("nombre", String(200)),
                   Column("tipo", String(20)), Column("origen", String(200)), Column("tamano", Integer),
                   Column("recibida", Float))
eventos = Table("eventos", meta, Column("caso", String(40), primary_key=True),
                Column("id", String(16), primary_key=True), Column("ts", Float, index=True), Column("datos", JSON))
relaciones = Table("relaciones", meta, Column("n", Integer, primary_key=True),
                   Column("caso", String(40), index=True), Column("datos", JSON))
hallazgos = Table("hallazgos", meta, Column("caso", String(40), primary_key=True),
                  Column("id", String(16), primary_key=True), Column("datos", JSON))
experimentos = Table("experimentos", meta, Column("n", Integer, primary_key=True),
                     Column("caso", String(40), index=True), Column("creado", Float), Column("datos", JSON))
# Dos registros no pueden tener el mismo «anterior»: la base misma impide que la cadena se bifurque.
bitacora = Table("bitacora", meta, Column("n", Integer, primary_key=True), Column("caso", String(40), index=True),
                 Column("ts", Float), Column("actor", String(80)), Column("accion", String(60)),
                 Column("detalle", JSON), Column("anterior", String(64)), Column("huella", String(64)),
                 UniqueConstraint("caso", "anterior"))


class Almacen:
    def __init__(self, direccion: str):
        self.motor = create_engine(direccion)
        self._turno = threading.Lock()
        meta.create_all(self.motor)

    def filas(self, tabla: Table, caso: str | None = None, orden: str | None = None) -> list[dict]:
        consulta = select(tabla)
        if caso is not None:
            consulta = consulta.where(tabla.c.caso == caso)
        if orden:
            consulta = consulta.order_by(tabla.c[orden])
        with self.motor.connect() as c:
            return [dict(f) for f in c.execute(consulta).mappings()]

    def agregar(self, tabla: Table, filas: list[dict]) -> None:
        if filas:
            with self.motor.begin() as c:
                c.execute(insert(tabla), filas)

    def reemplazar(self, tabla: Table, caso: str, filas: list[dict]) -> None:
        """Borra e inserta en una sola transacción: nadie ve el caso a medias."""
        with self.motor.begin() as c:
            c.execute(delete(tabla).where(tabla.c.caso == caso))
            if filas:
                c.execute(insert(tabla), filas)

    def anotar(self, caso: str, actor: str, accion: str, **detalle) -> dict:
        """Añade un eslabón a la bitácora del caso."""
        with self._turno, self.motor.begin() as c:
            ultimo = c.execute(select(bitacora.c.huella).where(bitacora.c.caso == caso)
                               .order_by(bitacora.c.n.desc()).limit(1)).scalar()
            fila = {"caso": caso, "ts": round(time.time(), 3), "actor": actor, "accion": accion,
                    "detalle": detalle, "anterior": ultimo or INICIO}
            fila["huella"] = sellar(fila["anterior"], fila)
            c.execute(insert(bitacora), fila)
            return fila
