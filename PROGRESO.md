# Progreso

## Hecho

- 2026-12-03: repositorio y archivos iniciales creados.
- 2026-12-03: fase 0. Estructura y opciones de la línea de comandos. 4 pruebas pasan. Todavía no lee ni mueve archivos.
- 2026-12-03: fase 1. Reglas leídas y validadas. 21 pruebas pasan en Windows y en Ubuntu, y detectan 24 alteraciones hechas a propósito.
- 2026-12-03: fase 2. Plan calculado sin mover nada. 45 pruebas en Windows y en Ubuntu, con 2 omitidas en cada uno que cubre el otro. 24 alteraciones detectadas entre ambos.
- 2026-12-03: fase 3. Movimiento sin sobrescribir. 66 pruebas, con 4 omitidas en Windows y 3 en Ubuntu. Probado con `--aplicar` solo en una carpeta de muestra.
- 2026-12-03: fase 4. Reporte, registro y protecciones. 96 pruebas, con 5 omitidas en cada sistema. 32 alteraciones detectadas entre Windows y Ubuntu.
- 2026-12-03: fase 5. Carpeta de muestra, README y capturas. 101 pruebas, con 5 omitidas en cada sistema.
- 2026-12-03: Pull Requests 1 a 6 fusionados. La persona dueña dio el proyecto por terminado y se creó la etiqueta `v1.0.0` en `803c05d`.

## Pendiente

- Probar en macOS y abrir el CSV en Excel.

## Decisiones

- 2026-12-03: hacer el primer commit directo en `main`, porque un Pull Request necesita una rama base. El resto pasa por ramas.
- 2026-12-03: guardar el reporte en `reportes/` si no se indica otro lugar, para que la simulación no toque la carpeta analizada.
- 2026-12-03: prever los conflictos de nombres también en la simulación, para que el plan coincida con lo que hará `--aplicar`.
- 2026-12-03: rechazar categorías que salgan de la carpeta, como `..` o una ruta absoluta.
- 2026-12-03: no aceptar abreviaturas de las opciones, para que mover archivos exija escribir `--aplicar` completo.
- 2026-12-03: rechazar categorías que solo cambian en mayúsculas, porque en Windows serían la misma carpeta.
- 2026-12-03: marcar con error, sin mover, cuando la carpeta de destino es un enlace o hay un archivo con ese nombre.
- 2026-12-03: mover con `os.rename` en Windows y con `os.link` y `os.unlink` en otros sistemas, porque ambas formas fallan si el destino existe. `shutil.move` podría reemplazarlo.
- 2026-12-03: volver a comprobar todo al mover, porque la carpeta puede cambiar después del plan.
- 2026-12-03: crear el reporte antes de mover, para no mover archivos sin dejar constancia.
- 2026-12-03: anteponer un apóstrofo en el reporte a los textos que empiezan como fórmula, porque Excel podría ejecutarlos.
- 2026-12-03: agregar `protecciones.py`, que no estaba en la ficha, y comparar carpetas por su identidad y no por su texto.
- 2026-12-03: negarse también en la carpeta personal, en `AppData`, en carpetas ocultas y en las que contienen algo protegido.
- 2026-12-03: en las protecciones manda la carpeta marcada más cercana, para que el proyecto siga protegido aunque esté en la carpeta temporal.
- 2026-12-03: las capturas muestran la salida real del programa, pasada a imagen con Edge.
