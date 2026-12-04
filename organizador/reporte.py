"""Escribe el reporte CSV y el registro de eventos."""

import csv
import logging
from pathlib import Path

COLUMNS = ["archivo", "origen", "destino", "accion", "resultado"]


class ReportError(Exception):
    """El reporte no se puede crear o escribir. El mensaje es para la persona."""


def default_path(folder, now):
    """Nombre con fecha y hora. Si ya existe, agrega un número."""
    base = f"reporte-{now:%Y%m%d-%H%M%S}"
    path, number = folder / f"{base}.csv", 1
    while path.exists() or log_path(path).exists():
        number += 1
        path = folder / f"{base}-{number}.csv"
    return path


def log_path(path):
    return Path(f"{path}.log")


def safe_cell(text):
    """Excel puede ejecutar una celda que empieza como fórmula. El apóstrofo hace que la trate como texto."""
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def row(result):
    values = [
        result.step.source.name,
        str(result.step.source),
        str(result.target),
        "MOVIDO" if result.moved else "SIMULADO",
        result.status,
    ]
    return [safe_cell(value) for value in values]


class Report:
    """Reporte y registro abiertos desde antes de mover. Cada fila se escribe al momento."""

    def __init__(self, path):
        self.path = path
        self.log = None
        try:
            # "x" falla si ya existe: no se sobrescribe un reporte anterior.
            self.file = open(path, "x", encoding="utf-8-sig", errors="backslashreplace", newline="")
        except OSError as error:
            raise ReportError(describe(path, error)) from None
        try:
            self.handler = logging.FileHandler(log_path(path), mode="x", encoding="utf-8", errors="backslashreplace")
        except OSError as error:
            self.file.close()
            path.unlink()
            raise ReportError(describe(log_path(path), error)) from None
        self.handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        self.log = logging.Logger("organizador", logging.INFO)
        self.log.addHandler(self.handler)
        self.writer = csv.writer(self.file)
        self.write(COLUMNS)

    def write(self, values):
        try:
            self.writer.writerow(values)
            self.file.flush()
        except (OSError, ValueError) as error:
            raise ReportError(f"No se puede escribir el reporte {self.path}: {error}") from None

    def add(self, result):
        self.write(row(result))
        if result.error:
            self.log.error("%s: %s", result.step.source, result.error)
        else:
            self.log.info("%s %s -> %s", "Movido" if result.moved else "Simulado", result.step.source, result.target)

    def close(self):
        self.handler.close()
        self.file.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def describe(path, error):
    if isinstance(error, FileExistsError):
        return f"Ya existe {path}. Elige otro nombre para el reporte."
    return f"No se puede crear {path}: {error.strerror or error}"
