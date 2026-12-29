# Trabajos anteriores

Revisión hecha el 29 de diciembre de 2026 a partir de las páginas y los artículos enlazados. No es una búsqueda exhaustiva
ni una búsqueda de patentes.

## Herramientas

| Proyecto | Qué hace | Qué se descarta como novedad |
|---|---|---|
| [OWASP PTK](https://owasp.org/projects/penetration-testing-kit) | Prueba aplicaciones desde la sesión real del navegador: inspección, repetición y análisis | Capturar y repetir tráfico |
| [WSHawk](https://github.com/regaan/wshawk) | Repetición y comparación con identidades en HTTP y WebSocket, con evidencias y procedencia | Comparar identidades y guardar evidencia verificable |
| [Hadrian](https://docs.praetorian.com/articles/2293307-hadrian-api-security-testing) | Prueba cada punto de una API con cada rol, incluidas escrituras y borrados | La matriz de permisos |
| Zeek | Convierte tráfico en registros de conexiones | Analizar paquetes. Ark importa su `conn.log` |
| [Plaso](https://github.com/Log2Timeline/plaso) | Reúne muchos tipos de registro en una sola línea temporal | La línea temporal de varias fuentes |

«WebForensics», citado en la propuesta original, no apareció como un repositorio identificable en la búsqueda. Queda
pendiente revisarlo si se consigue su dirección.

## Investigación académica

| Trabajo | Idea | Relación con Ark |
|---|---|---|
| Delta debugging (Zeller y Hildebrandt, 2002) | Reducir una entrada que falla hasta lo imprescindible | La secuencia mínima usa esta idea |
| [LDX](https://www.cs.purdue.edu/homes/dxu/pubs/ASPLOS16.pdf) (ASPLOS 2016) | Inferir causalidad alterando una entrada y comparando dos ejecuciones | Es la base contrafactual. LDX altera llamadas al sistema de un programa; Ark altera pasos web, identidades y sesiones |
| [MCI](https://www.csl.sri.com/~vinod/papers/mci_ndss18.pdf) (NDSS 2018) | Usa LDX fuera de línea para aprender modelos causales de registros de auditoría | Mismo espíritu: experimentar aparte y aplicar lo aprendido al registro original |
| [OmegaLog](https://ndss-symposium.org/ndss-paper/omegalog-high-fidelity-attack-investigation-via-transparent-multi-layer-log-analysis) (NDSS 2020) | Une registros de aplicación con la auditoría del sistema en un solo grafo | La unión entre capas no es nueva |
| [ALchemist](https://www.cs.purdue.edu/homes/yu759/ALchemist.pdf) | Funde registros de aplicación y auditoría sin instrumentar | Igual que el anterior |
| [Grafos de procedencia, revisión](https://arxiv.org/pdf/2006.01722) | Resume el problema de la «explosión de dependencias»: demasiadas relaciones falsas | Ark lo enfrenta marcando la certeza de cada relación y refutando las que no resisten |

## Lo que Ark investiga

Ninguna pieza por separado es nueva. La hipótesis es que combinarlas de esta forma ayuda:

1. La intervención se hace sobre **pasos web, identidades y sesiones**, y el efecto se mide en **todas las capas** a la vez.
2. El **mismo analizador** que levantó la sospecha decide en cada ensayo si el fallo volvió.
3. Cada relación del grafo original **sube o baja de nivel** según lo que ocurrió en la réplica.
4. El sistema entrega también **lo que no puede saber** y qué registro haría falta.

No se afirma que nadie lo haya hecho antes. Falta una revisión académica completa y una comparación directa con esas
herramientas en escenarios equivalentes.
