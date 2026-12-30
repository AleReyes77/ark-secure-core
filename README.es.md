# Ark Secure Core

[English](README.md)

Ark reúne evidencias del navegador, la red, la aplicación y Linux, las une en un solo grafo y después **comprueba cuáles de
esas uniones son causas**. Repite el incidente en celdas limpias y cerradas, quita un paso cada vez y mira qué desaparece en
las demás capas. Lo que no puede probar, lo dice.

![Grafo del caso de demostración: seis pasos en los carriles navegador, red, servidor, identidad y sistema, que terminan en un hallazgo confirmado](docs/imagenes/investigacion.png)

> **Estado:** prototipo de investigación (0.1.0). Los experimentos activos solo corren contra el laboratorio incluido.

## La pregunta que responde

> A una persona le quitaron un rol y, dos milisegundos después, el sistema operativo ejecutó una exportación. ¿Una cosa llevó
> a la otra o solo ocurrieron cerca?

Cada relación lleva uno de cinco niveles de certeza, y solo el más alto se llama causa:

| Nivel | Qué hace falta |
|---|---|
| **Demostrada** | En la réplica, al quitar el primer evento el segundo desapareció siempre (prueba exacta de Fisher, p ≤ 0,05) |
| **Mecanismo registrado** | Un registro los ata: mismo identificador de petición, mismo hilo durante la petición, proceso padre e hijo |
| **Dato compartido** | Misma sesión, cuenta o conexión |
| **Solo cercanía** | Ocurrieron cerca en el tiempo. No se sabe nada más |
| **Refutada** | En la réplica, el segundo ocurrió igual sin el primero |

## Empezar

Hace falta Linux o WSL con Python 3.12 o posterior, Node.js 24 y `bubblewrap` (`sudo apt install bubblewrap`).

En Ubuntu 26.04 el perfil de AppArmor `bwrap-userns-restrict` impide capturar la red dentro de la celda. Ark funciona igual, pero
sin esa capa, y el caso lo avisa. En WSL no ocurre.

```bash
bash scripts/preparar.sh
~/.venvs/ark/bin/ark servir
```

Abre la dirección que aparece y pulsa **Crear caso de demostración**. En unos diez segundos provoca un fallo real de
autorización en el laboratorio, lo investiga y demuestra su causa. En VS Code con Windows basta con F5.

Con Docker y PostgreSQL: `ARK_DB_CLAVE=una-clave-larga docker compose up --build`. La llave de acceso está en
`docker compose logs ark`.

## Órdenes

| Orden | Qué hace |
|---|---|
| `ark servir` | Abre el panel en `http://127.0.0.1:5620` |
| `ark demostracion` | Provoca, investiga y prueba un incidente de laboratorio |
| `ark nuevo NOMBRE --activo --autoriza "Tu nombre"` | Crea un caso. Sin `--activo` solo observa |
| `ark importar CASO archivo.har app.jsonl red.pcap audit.log` | Añade evidencias y analiza |
| `ark linux CASO --raiz labs/linux` | Revisa la configuración de Linux sin cambiar nada |
| `ark experimentar CASO rol-obsoleto` | Repite un escenario y busca su causa |
| `ark informe CASO` | Escribe el informe en Markdown (`--json` para datos) |
| `ark regresion CASO rol-obsoleto` | Escribe una prueba de pytest que vigila el fallo |
| `ark verificar CASO` | Comprueba que nada fue alterado |
| `ark medir` | Mide el motor contra causas conocidas |
| `ark enviar CASO archivo --servidor https://…` | Manda una evidencia a otro Ark. Solo usa la biblioteca estándar |

## Resultados medidos

Cinco escenarios cuya causa se conoce de antemano. Cada método señala los pasos que cree responsables:

| Método | Precisión | Recall |
|---|---|---|
| Cercanía en el tiempo | 0,60 | 1,00 |
| Datos compartidos y mecanismos registrados | 0,71 | 1,00 |
| **Experimento** | **1,00** | **1,00** |

Es una medición pequeña, escrita por el mismo autor del motor y en un laboratorio determinista. Demuestra que el método
funciona ahí, no en todas partes. Se repite con `ark medir`. Detalle y límites:
[método y resultados](docs/research/metodo-y-resultados.md).

## Documentación

[Arquitectura](docs/architecture/arquitectura.md), [trabajos anteriores](docs/research/anterioridades.md),
[modelo de amenazas](docs/threat-model/modelo-de-amenazas.md), [decisiones](docs/decisions/decisiones.md) y
[política de seguridad](SECURITY.md).

Úsalo solo con sistemas tuyos o con permiso por escrito.

## Licencia

[AGPL-3.0](LICENSE). Copyright © 2026 Alejandro Reyes.
