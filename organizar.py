"""Ordena los archivos de una carpeta en subcarpetas según su tipo."""

import argparse
import sys
from pathlib import Path

from organizador.reglas import RulesError, load_rules

PROJECT = Path(__file__).resolve().parent


def build_parser():
    parser = argparse.ArgumentParser(
        prog="organizar.py",
        allow_abbrev=False,
        description="Ordena los archivos de una carpeta en subcarpetas según su tipo. "
                    "Sin --aplicar solo muestra el plan y no mueve nada.",
    )
    parser.add_argument("ruta", type=Path, help="carpeta que se quiere ordenar")
    parser.add_argument("--aplicar", action="store_true", help="mueve los archivos de verdad")
    parser.add_argument("--reglas", type=Path, default=PROJECT / "reglas.json", metavar="JSON",
                        help="archivo con las extensiones de cada categoría (por defecto, reglas.json)")
    parser.add_argument("--reporte", type=Path, metavar="CSV",
                        help="dónde guardar el reporte (por defecto, en la carpeta reportes del proyecto)")
    return parser


def main(arguments=None):
    options = build_parser().parse_args(arguments)
    try:
        rules = load_rules(options.reglas)
    except RulesError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"Reglas cargadas: {len(rules)} extensiones. El programa todavía no lee ni mueve archivos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
