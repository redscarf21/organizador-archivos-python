"""Ordena los archivos de una carpeta en subcarpetas según su tipo."""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from organizador.escaneo import ScanError, build_plan, resolve_folder
from organizador.movimiento import RENAMED, apply_step, simulate_step
from organizador.protecciones import ProtectedError, check_folder, system_protections
from organizador.reglas import RulesError, load_rules
from organizador.reporte import Report, ReportError, default_path

PROJECT = Path(__file__).resolve().parent
REPORTS = PROJECT / "reportes"

EXIT_OK, EXIT_REFUSED, EXIT_WITH_ERRORS, EXIT_INTERRUPTED = 0, 1, 3, 130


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


def report_path(option):
    if option:
        return option
    try:
        REPORTS.mkdir(exist_ok=True)
    except OSError as error:
        raise ReportError(f"No se puede crear {REPORTS}: {error.strerror}") from None
    return default_path(REPORTS, datetime.now())


def run(options):
    rules = load_rules(options.reglas)
    folder = resolve_folder(options.ruta)
    check_folder(folder, system_protections(PROJECT))
    plan = build_plan(folder, rules, [Path(__file__), options.reglas])
    # El reporte se crea después del plan, y por eso no se mueve aunque esté en la misma carpeta.
    path = report_path(options.reporte)

    errors = 0
    with Report(path) as report:
        report.log.info("%s en %s: %d archivos", "Modo real" if options.aplicar else "Simulación", folder, len(plan))
        for step in plan:
            result = apply_step(step) if options.aplicar else simulate_step(step)
            print(describe(result, folder))
            report.add(result)
            errors += bool(result.error)
        done = len(plan) - errors
        summary = f"{done} archivos {'movidos' if options.aplicar else 'por mover'}, {errors} con error."
        report.log.info(summary)
    print(summary)
    if not options.aplicar:
        print("Simulación: no se movió nada. Para mover, agrega --aplicar.")
    print(f"Reporte: {path}")
    return EXIT_WITH_ERRORS if errors else EXIT_OK


def main(arguments=None):
    # Un nombre que la terminal no puede mostrar no debe detener el programa.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")

    options = build_parser().parse_args(arguments)
    try:
        return run(options)
    except (RulesError, ScanError, ProtectedError, ReportError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return EXIT_REFUSED
    except KeyboardInterrupt:
        print("Interrumpido. Lo que ya se movió está en el reporte.", file=sys.stderr)
        return EXIT_INTERRUPTED


if __name__ == "__main__":
    sys.exit(main())
