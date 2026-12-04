# Organizador de archivos

A command line tool that sorts the files of a folder into subfolders by type.
Built with Python and its standard library only. It simulates by default and never overwrites.
This is a student project.

## Qué hace

- Clasifica los archivos de una carpeta por extensión, según un archivo de reglas.
- Por defecto **solo simula**: muestra el plan y no mueve nada.
- Con `--aplicar` mueve los archivos. Si el nombre ya existe, renombra el nuevo y no toca el anterior.
- Deja un reporte CSV y un registro de eventos.
- Se niega a trabajar en carpetas del sistema.

## Seguridad

Revisa siempre la simulación antes de usar `--aplicar`. El programa no borra archivos, pero **no tiene una opción para deshacer**: el reporte indica dónde estaba cada archivo.

## Instalación

Python 3.12 o más nuevo. No hay que instalar nada más.

```
git clone https://github.com/redscarf21/organizador-archivos-python.git
cd organizador-archivos-python
```

## Uso

Para probar sin riesgo, crea una carpeta con archivos falsos:

```
python ejemplos/crear_muestra.py muestra
python organizar.py muestra
python organizar.py muestra --aplicar
```

| Opción | Qué hace |
|---|---|
| `--aplicar` | Mueve los archivos de verdad |
| `--reglas otro.json` | Usa otras reglas |
| `--reporte salida.csv` | Elige dónde guardar el reporte. Si ya existe, no lo sobrescribe |

Sin `--reporte`, el reporte queda en la carpeta `reportes` del proyecto.

| Código de salida | Significado |
|---|---|
| 0 | Todo bien |
| 1 | No se hizo nada o no se pudo escribir el reporte |
| 2 | Opciones mal escritas |
| 3 | Terminó, pero algún archivo tuvo un error |
| 130 | Se interrumpió |

Simulación:

![Simulación](docs/capturas/simulacion.png)

Modo real sobre la muestra:

![Modo real](docs/capturas/aplicar.png)

Reporte:

![Reporte](docs/capturas/reporte.png)

## Reglas

`reglas.json` tiene el nombre de cada carpeta y sus extensiones, en minúsculas y con punto. Lo que no coincide va a `Otros`.

```json
{
  "Imagenes": [".jpg", ".png"],
  "Documentos": [".pdf", ".txt"]
}
```

## Qué se ignora

Subcarpetas, archivos ocultos, enlaces simbólicos, accesos directos, el propio programa y el archivo de reglas.

## Pruebas

```
python -m unittest
```

Usan carpetas temporales. Las pruebas de protecciones consultan carpetas del sistema para comprobar que el programa se niega, pero no listan ni cambian su contenido.

## Decisiones

- **Simulación por defecto:** mover archivos por error es peor que escribir una opción más. Tampoco se aceptan abreviaturas de `--aplicar`.
- **No sobrescribir:** comprobar y después mover deja un instante en que otro programa puede crear el mismo nombre. Por eso se usan operaciones que fallan si el destino existe: `os.rename` en Windows y `os.link` en otros sistemas.
- **Reporte antes de mover:** si no se puede crear, no se mueve nada.
- **Fórmulas:** Excel puede ejecutar una celda que empieza con `=`. En el reporte esos textos llevan un apóstrofo.
- **Protecciones:** las carpetas se comparan por su identidad y no por su texto, para que otra forma de escribir la ruta no las evite.

## Limitaciones

- Solo ordena el primer nivel de la carpeta.
- No mueve si la carpeta de destino está en otro disco. Fuera de Windows necesita un disco que admita enlaces duros. En esos casos anota el error.
- No se puede ordenar la carpeta personal, solo las que están dentro.
- Desde WSL no protege las carpetas de Windows.
- Si hay reportes antiguos dentro de la carpeta, se ordenan como cualquier CSV.
- Probado en Windows y en Ubuntu con WSL. No se probó en macOS.

## Mejoras futuras

- Deshacer lo último con el reporte.
- Modo recursivo.
- Clasificar también por fecha.
