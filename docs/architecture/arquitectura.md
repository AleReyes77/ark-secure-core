# Arquitectura

Ark es un monolito modular: un solo programa, dividido en piezas que se comunican por un formato común de evento. No hay
microservicios porque nada los necesita todavía ([decisión 1](../decisions/decisiones.md)).

```mermaid
flowchart LR
  subgraph Fuentes
    HAR[HAR / Burp]
    APP[Registro de la aplicación]
    PCAP[PCAP / Zeek]
    LIN[auditd / sensor / configuración]
  end
  Fuentes --> COL[Recolectores]
  COL -->|original| BOV[(Bóveda)]
  COL -->|eventos| ALM[(Almacén)]
  ALM --> COR[Correlación]
  ALM --> ANA[Analizadores]
  COR --> MOT[Motor causal]
  ANA --> MOT
  MOT -->|hipótesis| LAB[Laboratorio de repetición]
  LAB -->|evidencias nuevas| COL
  MOT --> INF[Informe, API, panel y CLI]
```

La flecha que vuelve del laboratorio a los recolectores es la pieza central. Cada ensayo se observa con el mismo código que
lee un incidente real, y el mismo analizador que levantó la sospecha decide si el fallo volvió a ocurrir.

## Dónde está cada módulo

| Módulo | Archivos |
|---|---|
| 01 WebFlow | `ark/collectors/http.py`, `ark/collectors/burp_import.py`, `ark/analyzers/web_security.py` |
| 02 Packet Forensics | `ark/collectors/network.py`, `ark/analyzers/network_forensics.py` |
| 03 Linux Watch | `ark/collectors/linux.py`, `ark/analyzers/linux_security.py`, `labs/web/sensor.py` |
| 04 Identity Graph | `ark/analyzers/identity.py` |
| 05 Causal Engine | `ark/core/correlation.py`, `ark/core/causal_engine.py` |
| 06 Evidence Vault | `ark/core/evidence.py`, `ark/core/storage.py` |
| 07 Replay Lab | `ark/replay/`, `labs/web/` |
| 08 Security Intelligence | `ark/reporting/report.py`, `apps/dashboard/` |

`ark/servicio.py` ordena los pasos. La API y la línea de comandos son dos puertas al mismo servicio.

## Una celda

Cada ensayo corre en un espacio nuevo creado con bubblewrap: `/usr` de solo lectura, sin variables de entorno del equipo,
sin ver otros procesos y con una red propia que solo contiene la interfaz local. Dentro están la aplicación, el cliente que
da los pasos y el capturador de paquetes. Al terminar solo sobreviven los archivos de evidencia.

Si bubblewrap no está disponible (por ejemplo, dentro de un contenedor), el ensayo corre como un proceso normal en
`127.0.0.1` y sin captura de red. El informe siempre dice cuál de los dos modos se usó.
