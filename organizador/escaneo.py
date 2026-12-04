"""Lista los archivos y decide su destino. No mueve ni crea nada."""

import os
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from organizador.reglas import DEFAULT_CATEGORY

SHORTCUTS = {".lnk", ".url", ".desktop"}
HIDDEN_ATTRIBUTES = stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM


class ScanError(Exception):
    """La carpeta no se puede analizar. El mensaje es para la persona."""


@dataclass(frozen=True)
class Step:
    """Un archivo y el lugar al que iría. Si hay problem, no se puede mover."""
    source: Path
    target: Path
    renamed: bool = False
    problem: str = ""


def name_key(name):
    """Clave para comparar nombres como Windows: sin distinguir mayúsculas."""
    return unicodedata.normalize("NFC", name).casefold()


def resolve_folder(path):
    try:
        folder = path.resolve(strict=True)
    except FileNotFoundError:
        raise ScanError(f"No existe la carpeta: {path}") from None
    except (OSError, ValueError, RuntimeError):
        raise ScanError(f"No se puede abrir la carpeta: {path}") from None
    if not folder.is_dir():
        raise ScanError(f"No es una carpeta: {path}")
    return folder


def build_plan(folder, rules, ignored=()):
    """Arma el plan de los archivos del primer nivel de una carpeta ya resuelta."""
    ignored = {path.resolve() for path in ignored}
    targets = {}
    plan = []
    for name in list_files(folder):
        source = folder / name
        if source not in ignored:
            category = rules.get(source.suffix.lower(), DEFAULT_CATEGORY)
            if category not in targets:
                targets[category] = read_target(folder / category)
            plan.append(plan_file(source, folder / category, *targets[category]))
    return plan


def list_files(folder):
    """Nombres de los archivos que se pueden ordenar, siempre en el mismo orden."""
    try:
        with os.scandir(folder) as entries:
            names = [entry.name for entry in entries if is_candidate(entry)]
    except OSError as error:
        raise ScanError(f"No se puede leer la carpeta {folder}: {error.strerror}") from None
    return sorted(names, key=lambda name: (name_key(name), name))


def is_candidate(entry):
    """Descarta carpetas, enlaces, accesos directos y archivos ocultos."""
    # Sin seguir enlaces, un enlace simbólico no cuenta como archivo.
    if not entry.is_file(follow_symlinks=False):
        return False
    if entry.name.startswith(".") or Path(entry.name).suffix.lower() in SHORTCUTS:
        return False
    attributes = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
    return not attributes & HIDDEN_ATTRIBUTES


def check_target(directory):
    """Devuelve el problema que impide usar la carpeta de destino, o un texto vacío."""
    if directory.is_symlink() or directory.is_junction():
        return f"«{directory.name}» es un enlace y llevaría el archivo a otro lugar"
    if directory.exists() and not directory.is_dir():
        return f"ya existe un archivo llamado «{directory.name}»"
    return ""


def taken_names(directory):
    return {name_key(name) for name in os.listdir(directory)} if directory.exists() else set()


def read_target(directory):
    """Devuelve los nombres ocupados en la carpeta de destino y el problema, si no se puede usar."""
    problem = check_target(directory)
    if problem:
        return set(), problem
    try:
        return taken_names(directory), ""
    except OSError:
        return set(), f"no se puede leer la carpeta «{directory.name}»"


def plan_file(source, directory, taken, problem):
    if problem:
        return Step(source, directory / source.name, problem=problem)
    name = free_name(source.name, taken)
    taken.add(name_key(name))
    return Step(source, directory / name, renamed=name != source.name)


def free_name(name, taken):
    """Devuelve el mismo nombre o, si está ocupado, «nombre (1).ext» con el primer número libre."""
    path = Path(name)
    candidate, number = name, 0
    while name_key(candidate) in taken:
        number += 1
        candidate = f"{path.stem} ({number}){path.suffix}"
    return candidate
