"""Crea una carpeta de prueba con archivos falsos."""

import sys
from pathlib import Path

NAMES = [
    "foto.jpg", "FOTO 2.JPG", "dibujo.png", "informe.pdf", "notas de clase.txt", "cuentas.xlsx", "datos.csv",
    "canción.mp3", "video corto.mp4", "respaldo.zip", "programa.py", "LEEME", "archivo.desconocido",
    ".oculto.txt", "acceso directo.lnk",
    # Este ya existe en Imagenes: sirve para ver el renombrado.
    "Imagenes/foto.jpg",
]


def create_sample(folder):
    """No escribe en una carpeta que ya tenga contenido."""
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise FileExistsError(f"La carpeta no está vacía: {folder}")
    for name in NAMES:
        path = folder / name
        path.parent.mkdir(exist_ok=True)
        with open(path, "x", encoding="utf-8") as file:
            file.write(f"Archivo falso de prueba: {name}\n")


def main(arguments):
    if len(arguments) != 1:
        print("Uso: python ejemplos/crear_muestra.py RUTA", file=sys.stderr)
        return 2
    try:
        create_sample(Path(arguments[0]))
    except OSError as error:
        print(f"Error: {error.strerror or error}", file=sys.stderr)
        return 1
    print(f"Muestra creada en {arguments[0]}: {len(NAMES)} archivos.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
