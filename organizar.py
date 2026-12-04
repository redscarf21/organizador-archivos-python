"""Ordena los archivos de una carpeta en subcarpetas según su tipo."""

import argparse
import sys
from pathlib import Path

from organizador.escaneo import ScanError, build_plan, resolve_folder
from organizador.movimiento import RENAMED, apply_plan, simulate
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


def describe(result, folder):
    name = result.step.source.name
    if result.error:
        return f"ERROR: {result.error}: {name}"
    note = " (RENOMBRADO)" if result.status == RENAMED else ""
    return f"{name} -> {result.target.relative_to(folder)}{note}"


def main(arguments=None):
    # Un nombre que la terminal no puede mostrar no debe detener el programa.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")

    options = build_parser().parse_args(arguments)
    ignored = [Path(__file__), options.reglas]
    if options.reporte:
        ignored.append(options.reporte)
    try:
        rules = load_rules(options.reglas)
        folder = resolve_folder(options.ruta)
        plan = build_plan(folder, rules, ignored)
    except (RulesError, ScanError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    results = apply_plan(plan) if options.aplicar else simulate(plan)
    for result in results:
        print(describe(result, folder))
    errors = sum(1 for result in results if result.error)
    done = len(results) - errors
    if options.aplicar:
        print(f"{done} archivos movidos, {errors} con error.")
    else:
        print(f"{done} archivos por mover, {errors} con error.")
        print("Simulación: no se movió nada. Para mover, agrega --aplicar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
