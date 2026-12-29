# Modelo de amenazas

## Qué se protege

Las evidencias originales (contienen cookies, contraseñas y datos personales), la integridad de la bitácora y el equipo de
quien investiga.

## Riesgos y respuestas

| Riesgo | Respuesta | Lo que queda |
|---|---|---|
| Una evidencia preparada para atacar al lector | XML con entidades rechazado, límites de tamaño, paquetes y eventos, y ningún texto ajeno se convierte en HTML | Un fallo en Scapy o en un lector de la biblioteca estándar |
| Alguien cambia una evidencia | Nombre igual a su SHA-256, comprobación en cada lectura | Se detecta, no se impide |
| Alguien cambia la bitácora | Cada registro incluye la huella del anterior | Quien controle todo el equipo puede rehacer la cadena completa. Guardar el sello fuera lo delata |
| Una página ajena habla con el servidor local | Llave en cabecera (no en cookie), lista de nombres permitidos, CSP sin orígenes externos | Otra persona con acceso a la misma cuenta del equipo |
| La llave se filtra | Viaja detrás de `#`, vive en la pestaña y se compara en tiempo constante | Queda visible en la terminal que abrió el servidor |
| Los secretos aparecen en el informe | Se cambian por una huella con clave antes de guardarse como evento | El ocultador de textos usa patrones y puede no reconocer un secreto poco común |
| Un experimento daña algo real | Solo existe un objetivo, el laboratorio, dentro de una celda sin red externa | Sin bubblewrap corre como proceso normal, y el informe lo dice |
| Un `X-Request-Id` falso une peticiones ajenas | También deben coincidir el método y la ruta | Un cliente puede repetir su propio identificador. Es un dato que él controla |

## Fuera de alcance

Un administrador malicioso del equipo, ataques físicos y exponer el servidor a Internet sin un proxy con HTTPS.
