"""Carpetas en las que el programa se niega a trabajar."""

import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

POSIX_SYSTEM = ("bin", "boot", "dev", "etc", "lib", "lib32", "lib64", "opt", "proc", "root", "run", "sbin", "snap",
                "srv", "sys", "usr", "var", "System", "Library", "Applications", "private/etc")
WINDOWS_SYSTEM = ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData")
WINDOWS_ROOT = ("$Recycle.Bin", "Recovery", "System Volume Information", "Boot")


class ProtectedError(Exception):
    """La carpeta está protegida. El mensaje es para la persona."""


@dataclass(frozen=True)
class Protections:
    """closed: ni la carpeta ni lo que contiene. exact: solo la carpeta. open: lo de adentro se permite."""
    closed: tuple = ()
    exact: tuple = ()
    open: tuple = ()


def identity(path):
    """Identifica la carpeta aunque se escriba de otra forma, como \\\\?\\C:\\Windows."""
    try:
        info = os.stat(path)
    except (OSError, ValueError):
        return None
    return (info.st_dev, info.st_ino)


def identities(paths):
    return {identity(path) for path in paths} - {None}


def system_protections(project):
    home = Path.home()
    closed = [project / name for name in ("organizador", "tests", "ejemplos", "reportes", ".git")]
    if sys.platform == "win32":
        closed += [Path(os.environ[name]) for name in WINDOWS_SYSTEM if os.environ.get(name)]
        drive = os.environ.get("SystemDrive", "C:")
        closed += [Path(f"{drive}\\{name}") for name in WINDOWS_ROOT]
        closed.append(home / "AppData")
    else:
        closed += [Path("/", name) for name in POSIX_SYSTEM]
        closed.append(home / "Library")
    temporary = Path(tempfile.gettempdir())
    return Protections(
        closed=tuple(closed),
        exact=(home, project, temporary),
        open=(temporary, Path("/run/media"), Path("/var/tmp")),
    )


def check_folder(folder, protections):
    """Recibe una carpeta ya resuelta. Lanza ProtectedError si no se debe ordenar."""
    parents = list(folder.parents)
    own = identity(folder)
    if os.path.ismount(folder):
        raise ProtectedError(f"No se puede ordenar la raíz de una unidad: {folder}")
    if own in identities(protections.exact):
        raise ProtectedError(f"Esta carpeta está protegida: {folder}")

    # Manda la carpeta marcada más cercana: se sube desde la elegida hasta encontrar una.
    closed, opened = identities(protections.closed), identities(protections.open)
    for path in [folder, *parents]:
        if identity(path) in closed:
            raise ProtectedError(f"Es una carpeta del sistema o de un programa: {folder}")
        if path.name.startswith("."):
            raise ProtectedError(f"Está dentro de una carpeta oculta: {folder}")
        if path != folder and identity(path) in opened:
            break

    above = [parent for path in protections.closed + protections.exact if path.exists() for parent in path.resolve().parents]
    if own in identities(set(above)):
        raise ProtectedError(f"Contiene carpetas protegidas: {folder}")
