"""Ordena los archivos de una carpeta en subcarpetas según su tipo."""

import argparse
import sys
from pathlib import Path

from organizador.escaneo import ScanError, build_plan, resolve_folder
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


def describe(step, folder):
    target = step.target.relative_to(folder)
    if step.problem:
        return f"ERROR: {step.problem}: {step.source.name}"
    return f"{step.source.name} -> {target}{' (RENOMBRADO)' if step.renamed else ''}"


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

    for step in plan:
        print(describe(step, folder))
    errors = sum(1 for step in plan if step.problem)
    print(f"{len(plan) - errors} archivos por mover, {errors} con error.")
    print("No se movió nada: el programa todavía no mueve archivos." if options.aplicar
          else "Simulación: no se movió nada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
