# Progreso

## Hecho

- 2026-12-03: repositorio y archivos iniciales creados.
- 2026-12-03: fase 0. Estructura y opciones de la línea de comandos. 4 pruebas pasan. Todavía no lee ni mueve archivos.
- 2026-12-03: fase 1. Reglas leídas y validadas. 21 pruebas pasan en Windows y en Ubuntu, y detectan 24 alteraciones hechas a propósito.
- 2026-12-03: fase 2. Plan calculado sin mover nada. 45 pruebas en Windows y en Ubuntu, con 2 omitidas en cada uno que cubre el otro. 24 alteraciones detectadas entre ambos.

## Pendiente

- Fase 3: mover sin sobrescribir.

## Decisiones

- 2026-12-03: hacer el primer commit directo en `main`, porque un Pull Request necesita una rama base. El resto pasa por ramas.
- 2026-12-03: guardar el reporte en `reportes/` si no se indica otro lugar, para que la simulación no toque la carpeta analizada.
- 2026-12-03: prever los conflictos de nombres también en la simulación, para que el plan coincida con lo que hará `--aplicar`.
- 2026-12-03: rechazar categorías que salgan de la carpeta, como `..` o una ruta absoluta.
- 2026-12-03: no aceptar abreviaturas de las opciones, para que mover archivos exija escribir `--aplicar` completo.
- 2026-12-03: rechazar categorías que solo cambian en mayúsculas, porque en Windows serían la misma carpeta.
- 2026-12-03: marcar con error, sin mover, cuando la carpeta de destino es un enlace o hay un archivo con ese nombre.
