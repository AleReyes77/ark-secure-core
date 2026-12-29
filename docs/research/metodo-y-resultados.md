# Método y resultados

## Pregunta

¿Se puede demostrar una relación causal entre una secuencia web, un cambio de identidad y un evento del sistema operativo, y
distinguirla de una coincidencia en el tiempo?

## Método

1. **Base.** Se repite el incidente *n* veces (5 por omisión), siempre desde el mismo estado inicial. Si no ocurre las *n*
   veces, el experimento termina: «no reproducido».
2. **Intervención.** Se repite *n* veces cambiando una sola cosa: se quita un paso, se cambia la identidad, se renueva la
   sesión o se usa la versión corregida.
3. **Placebo.** El paso que se quita deja una pausa en su lugar, para que el ensayo no dure menos.
4. **Veredicto.** Si el fallo deja de ocurrir siempre y la prueba exacta de Fisher da p ≤ 0,05, el paso es *necesario*. Si
   ocurre siempre, es *irrelevante*. Cualquier otra cosa es *no concluyente*. Con 5 y 5 repeticiones, p = 1/252 ≈ 0,004; con
   2 y 2, p = 1/6, y por eso el motor no afirma nada con tan pocas.
5. **Redundancia.** Si al juntar los pasos necesarios el fallo no aparece, hay causas que se suplen entre sí. El motor las
   busca quitando pasos uno por uno y las marca como *redundantes*.
6. **Traslado al caso.** Una relación del caso original sube a «demostrada» solo si, al quitar su primer evento, el segundo
   desaparece por completo en la réplica. Que ocurra menos veces no basta.

## Resultados del 29 de diciembre de 2026

| Escenario | Causas reales | Cercanía | Datos | Experimento | Celdas |
|---|---|---|---|---|---|
| documento-ajeno | 1, 5 | 1, 2, 3, 4, 5 | 1, 3, 4, 5 | 1, 5 | 45 |
| rol-obsoleto | 1, 2, 4, 6 | 1, 2, 3, 4, 5, 6 | 1, 2, 3, 4, 6 | 1, 2, 4, 6 | 50 |
| sesion-revocada | 1, 4, 5 | 1, 2, 3, 4, 5 | 1, 2, 4, 5 | 1, 4, 5 | 40 |
| doble-entrada | 1, 2, 4 | 1, 2, 3, 4 | 1, 2, 3, 4 | 1, 2, 4 | 60 |
| uso-legitimo | ninguna | ninguna | ninguna | ninguna | 20 |

| Métrica | Cercanía | Datos | Experimento |
|---|---|---|---|
| Aciertos | 12 | 12 | 12 |
| Pasos señalados de más | 8 | 5 | 0 |
| Precisión | 0,60 | 0,71 | 1,00 |
| Recall | 1,00 | 1,00 | 1,00 |

- **Repetibilidad:** los cinco experimentos dieron los mismos veredictos en dos corridas independientes.
- **Evidencia faltante:** al quitar una fuente por vez, el motor señaló la que faltaba en 15 de 15 casos.
- **Tiempo:** entre 1,5 y 7,4 segundos por experimento en un equipo de 12 núcleos.

## Límites

- Son cinco escenarios del mismo autor, sobre una sola aplicación pequeña y determinista.
- La cercanía sale perjudicada porque los pasos ocurren a milisegundos unos de otros. En un caso real estarían más separados.
- «Demostrada» se refiere a la réplica. Prueba cómo funciona el fallo, no quién actuó en el caso original.
- Una causa se define como condición necesaria en estas circunstancias. No mide cuánto contribuye cada una.
- El detector y el juez del efecto son el mismo analizador. Si el analizador entiende mal la política de acceso, el
  experimento confirmará su error. Por eso el alcance del caso pide declarar qué recursos son públicos.
- No se ha comparado con otras herramientas en escenarios equivalentes.
