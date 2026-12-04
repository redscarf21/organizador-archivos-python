"""Mueve los archivos sin sobrescribir."""

import os
import stat
from dataclasses import dataclass
from pathlib import Path

from organizador.escaneo import Step, check_target, free_name, name_key, taken_names

OK = "OK"
RENAMED = "RENOMBRADO"


@dataclass(frozen=True)
class Result:
    """Lo que pasó, o pasaría, con un archivo. Si hay error, el archivo sigue en su lugar."""
    step: Step
    target: Path
    moved: bool
    error: str = ""

    @property
    def status(self):
        if self.error:
            return f"ERROR: {self.error}"
        return RENAMED if self.target.name != self.step.source.name else OK


def simulate_step(step):
    return Result(step, step.target, moved=False, error=step.problem)


def simulate(plan):
    return [simulate_step(step) for step in plan]


def apply_plan(plan):
    """Mueve cada archivo. Un error se anota y no detiene a los demás."""
    return [apply_step(step) for step in plan]


def apply_step(step):
    if step.problem:
        return Result(step, step.target, moved=False, error=step.problem)
    try:
        target = move_to_free_name(step)
    except MoveError as error:
        return Result(step, step.target, moved=False, error=str(error))
    except OSError as error:
        return Result(step, step.target, moved=False, error=error.strerror or str(error))
    return Result(step, target, moved=True)


class MoveError(Exception):
    """El archivo no se puede mover. El mensaje es para la persona."""


def move_to_free_name(step):
    """La carpeta pudo cambiar desde que se hizo el plan: se vuelve a comprobar todo."""
    check_source(step.source)
    directory = step.target.parent
    problem = check_target(directory)
    if problem:
        raise MoveError(problem)
    directory.mkdir(exist_ok=True)
    name = step.target.name
    taken = set()
    while True:
        try:
            move_exclusive(step.source, directory / name)
            return directory / name
        except FileExistsError:
            # Alguien ocupó el nombre después de hacer el plan.
            taken |= taken_names(directory) | {name_key(name)}
            name = free_name(step.source.name, taken)


def check_source(source):
    try:
        mode = os.lstat(source).st_mode
    except FileNotFoundError:
        raise MoveError("el archivo ya no está") from None
    if not stat.S_ISREG(mode):
        raise MoveError("ya no es un archivo normal")


def move_exclusive(source, target):
    """Mueve dentro del mismo disco y falla si el destino existe. Nunca lo reemplaza."""
    if os.name == "nt":
        # En Windows, os.rename falla si el destino existe.
        os.rename(source, target)
        return
    # En otros sistemas os.rename reemplazaría el destino. os.link falla si existe.
    os.link(source, target, follow_symlinks=False)
    try:
        os.unlink(source)
    except OSError:
        # El destino es otro nombre del mismo archivo: quitarlo no pierde datos.
        os.unlink(target)
        raise
