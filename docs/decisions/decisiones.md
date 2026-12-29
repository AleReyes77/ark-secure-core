# Decisiones

**1. Monolito modular.** Un solo proceso con interfaces internas claras. Se separará un recolector cuando deba correr en otro
equipo, no antes.

**2. Celdas con bubblewrap en lugar de un contenedor por ensayo.** Un experimento necesita unas 50 celdas. Bubblewrap abre una
en décimas de segundo, sin servicio ni privilegios. Docker se usa para instalar Ark completo, no para cada ensayo.

**3. SQLite o PostgreSQL con el mismo código.** SQLite para una persona en su equipo; PostgreSQL para un servidor. SQLAlchemy
Core cubre los dos sin un ORM.

**4. No reescribir Zeek ni Burp.** Ark lee lo que ellos exportan. Scapy se usa solo para capturas pequeñas.

**5. Un sensor con `sys.addaudithook` en el laboratorio.** Observa la aplicación desde el intérprete, sin privilegios y sin
tocar su código. En un servidor real, ese papel lo cumple auditd.

**6. Reglas explícitas, sin IA.** Cada relación dice qué dato la sostiene. Un modelo que propusiera causas sin poder
explicarlas iría contra la pregunta de investigación.

**7. Solo el laboratorio como objetivo activo.** Permitir otros destinos exige límites, permisos y supervisión que esta
versión no tiene.

## Diferencias con la propuesta inicial

| Propuesta | En la versión 0.1 |
|---|---|
| Rust opcional en el agente | No hizo falta |
| PyShark | Se descartó: necesita tshark, y Scapy y Zeek ya cubren el uso |
| Playwright | Se aprovecha su exportación HAR; no se incluye como dependencia |
| Termux | `ark enviar` está preparado para usarse ahí, sin probar en un teléfono |
| Comparación con otras herramientas | Pendiente |
