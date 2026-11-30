"""Lectura barata y tolerante del entorno de GitHub Copilot CLI: ajustes (JSONC), plugins habilitados, versión instalada y carpeta de datos de los hooks.

Solo lectura. Nunca toca `config.json` (lleva credenciales). Los ajustes de usuario viven en `$COPILOT_HOME/settings.json` (por defecto `~/.copilot`);
los de repo, en `<repo>/.github/copilot/settings.json` y `settings.local.json`.
"""
import json
import os
import re
import subprocess

MIN_VERSION = (1, 0, 117)
VERSION_RX = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def copilot_home():
    return os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot")


def strip_jsonc(text):
    """Quita comentarios `//` y `/* */` y comas finales de un JSONC, respetando las cadenas."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1]); i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True; out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        else:
            out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def read_jsonc(path):
    """Objeto JSON del fichero o `{}` si falta o está roto."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.loads(strip_jsonc(f.read()))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def settings_files(repo=None):
    """Ficheros de ajustes, de menor a mayor prioridad: usuario, repo, repo local."""
    fs = [os.path.join(copilot_home(), "settings.json")]
    if repo:
        fs += [os.path.join(repo, ".github", "copilot", "settings.json"), os.path.join(repo, ".github", "copilot", "settings.local.json")]
    return fs


def merged_settings(repo=None):
    """Ajustes fusionados (claves de primer nivel; los diccionarios se fusionan un nivel)."""
    res = {}
    for f in settings_files(repo):
        for k, v in read_jsonc(f).items():
            res[k] = {**res[k], **v} if isinstance(res.get(k), dict) and isinstance(v, dict) else v
    return res


def enabled_plugin(name, repo=None):
    """¿Hay un plugin `name@<marketplace>` habilitado en los ajustes?"""
    ep = merged_settings(repo).get("enabledPlugins") or {}
    return any(k.split("@")[0] == name and v for k, v in ep.items())


def plugin_disabled(name, repo=None):
    """¿Algún `name@<marketplace>` figura explícitamente como deshabilitado en los ajustes? Si no aparece no se asume nada (puede venir de `--plugin-dir`)."""
    ep = merged_settings(repo).get("enabledPlugins") or {}
    return any(k.split("@")[0] == name and v is False for k, v in ep.items())


def hooks_disabled(repo=None):
    return bool(merged_settings(repo).get("disableAllHooks"))


def parse_version(text):
    m = VERSION_RX.search(text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def copilot_version(timeout=10):
    """(versión como tupla, texto) de `copilot --version`; (None, motivo) si no se puede obtener."""
    try:
        r = subprocess.run(["copilot", "--version"], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return None, "copilot no está en el PATH"
    except (OSError, subprocess.SubprocessError) as e:
        return None, str(e)
    v = parse_version(r.stdout)
    return v, (r.stdout.strip().splitlines() or [""])[0] if v else (r.stderr.strip() or "versión ilegible")


def plugin_data_dir(plugin="arkana-workspace"):
    """Carpeta de estado volátil de los hooks (nunca el repo): `COPILOT_PLUGIN_DATA` o `<COPILOT_HOME>/plugin-data/<plugin>`."""
    return os.environ.get("COPILOT_PLUGIN_DATA") or os.path.join(copilot_home(), "plugin-data", plugin)
