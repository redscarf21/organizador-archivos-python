"""Carga y valida el JSON de reglas."""

import json
import re

DEFAULT_CATEGORY = "Otros"

FORBIDDEN = set('<>:"/\\|?*')
RESERVED = {"con", "prn", "aux", "nul"} | {f"{name}{digit}" for name in ("com", "lpt") for digit in "123456789¹²³"}
EXTENSION = re.compile(r"\.[^\s.<>:\"/\\|?*]+")


class RulesError(Exception):
    """El archivo de reglas no se puede usar. El mensaje es para la persona."""


def load_rules(path):
    """Devuelve un diccionario con la categoría de cada extensión."""
    return build_rules(read_json(path))


def read_json(path):
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise RulesError(f"No existe el archivo de reglas: {path}") from None
    except UnicodeDecodeError:
        raise RulesError(f"El archivo de reglas no está en UTF-8: {path}") from None
    except OSError as error:
        raise RulesError(f"No se puede leer el archivo de reglas {path}: {error.strerror}") from None
    try:
        return json.loads(text, object_pairs_hook=reject_repeated_keys)
    except json.JSONDecodeError as error:
        raise RulesError(f"El archivo de reglas no es un JSON válido (línea {error.lineno}): {path}") from None
    except RecursionError:
        raise RulesError(f"El archivo de reglas tiene demasiados niveles: {path}") from None


def reject_repeated_keys(pairs):
    """Sin esto, json se queda con la última categoría repetida y pierde la primera."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise RulesError(f"La categoría «{key}» está repetida.")
        result[key] = value
    return result


def build_rules(data):
    if not isinstance(data, dict) or not data:
        raise RulesError("Las reglas deben ser un objeto con al menos una categoría y su lista de extensiones.")
    rules = {}
    names = {DEFAULT_CATEGORY.casefold(): DEFAULT_CATEGORY}
    for category, extensions in data.items():
        check_category(category)
        # En Windows, «Audio» y «audio» son la misma carpeta.
        previous = names.setdefault(category.casefold(), category)
        if previous != category:
            raise RulesError(f"Las categorías «{previous}» y «{category}» serían la misma carpeta.")
        if not isinstance(extensions, list):
            raise RulesError(f"La categoría «{category}» debe tener una lista de extensiones.")
        for extension in extensions:
            check_extension(extension, category)
            if extension in rules:
                raise RulesError(f"La extensión «{extension}» está repetida: en «{rules[extension]}» y en «{category}».")
            rules[extension] = category
    return rules


def check_category(name):
    """La categoría será una carpeta dentro de la analizada: no puede ser una ruta ni salir de ella."""
    problem = ""
    if not name.strip():
        problem = "está vacía"
    elif name != name.strip() or name.endswith("."):
        problem = "no puede empezar o terminar con espacios ni terminar en punto"
    elif name.startswith("."):
        problem = "no puede empezar con punto"
    elif any(char in FORBIDDEN or ord(char) < 32 for char in name):
        problem = "tiene caracteres que no se permiten en una carpeta"
    elif name.split(".")[0].strip().casefold() in RESERVED:
        problem = "es un nombre reservado de Windows"
    elif len(name) > 100:
        problem = "tiene más de 100 caracteres"
    if problem:
        raise RulesError(f"La categoría «{name}» {problem}.")


def check_extension(extension, category):
    if not isinstance(extension, str) or not EXTENSION.fullmatch(extension):
        raise RulesError(f"La extensión {extension!r} de «{category}» debe ser un texto como .pdf, con un solo punto al inicio.")
    if extension != extension.lower():
        raise RulesError(f"La extensión «{extension}» de «{category}» debe estar en minúsculas.")
