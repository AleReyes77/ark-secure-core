# Política de seguridad

## Reportar un fallo

No abras un *issue* público: así el fallo quedaría a la vista antes de arreglarse. Usa el canal privado de GitHub:
[Reportar en privado](https://github.com/AleReyes77/ark-secure-core/security/advisories/new).

Cuenta qué versión probaste, los pasos para repetirlo y qué podría lograr un atacante. Recibirás una primera respuesta en
un plazo de 7 días.

`labs/` contiene fallos puestos a propósito. No hace falta reportarlos.

## Uso autorizado

Ark investiga evidencias que ya tienes. Las pruebas activas solo corren contra el laboratorio incluido, dentro de una celda
sin salida a Internet, y exigen el nombre de quien las autoriza. Úsalo solo con sistemas tuyos o con permiso por escrito.

## Cómo se protege

- Las evidencias originales se guardan sin cambios, y pueden contener cookies y contraseñas. La carpeta de datos es privada
  (`~/.ark-secure-core`, permiso 700). No la subas a ningún repositorio.
- En los eventos, los informes y el panel, los secretos se reemplazan por una huella con clave.
- El servidor escucha solo en `127.0.0.1`. Para exponerlo hace falta un proxy con HTTPS.
- El detalle está en el [modelo de amenazas](docs/threat-model/modelo-de-amenazas.md).

## Cómo se protege el repositorio

- A `main` solo se llega con un *pull request* y commits firmados, después de pasar las pruebas.
- CodeQL analiza el código, Dependabot vigila las bibliotecas y GitHub rechaza los envíos que contengan claves.
- Cada versión de `main` queda firmada junto con la lista de sus bibliotecas (SBOM). Para comprobar una copia, descarga
  `codigo-….tar` de la ejecución de «Cadena de suministro» y usa
  `gh attestation verify codigo-….tar --repo AleReyes77/ark-secure-core`
