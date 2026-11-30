#!/usr/bin/env python3
"""install de arkana-agentic (repetible, --dry-run): carpetas y plugin habilitado. No escribe nada en los repos.

- Crea .arkana/arkana-agentic/{config,state,data} (700).
- Si los ajustes de Copilot lo tienen deshabilitado, lo habilita con `copilot plugin enable arkana-agentic@arkana` (no se edita `enabledPlugins` a mano); hay que
  reiniciar la sesión (`/restart`) después. Si no figura en los ajustes (instalado a otro nivel o con --plugin-dir) no se toca nada.
Las reglas del orquestador (templates/orquestador.md) las inyecta el hook de sesión `orchestrator.py` en la sesión de ARKANA: no hay ningún fichero de instrucciones.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "_core"))
import state  # noqa: E402
from arkana_core import datafiles  # noqa: E402

PLUGIN = "arkana-agentic"
PLUGIN_KEY = PLUGIN + "@arkana"


def user_settings():
    return os.path.join(os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot"), "settings.json")


def plugin_enabled():
    """True/False si los ajustes lo dicen de forma explícita; None si no hay ajustes o el plugin no figura."""
    d = datafiles.read_json(user_settings())
    ep = (d or {}).get("enabledPlugins") if isinstance(d, dict) else None
    vals = [v for k, v in (ep or {}).items() if k.split("@")[0] == PLUGIN]
    return None if not vals else any(bool(v) for v in vals)


def run(dry=False, no_settings=False):
    """-> [(estado, id, detalle)]."""
    items = []
    base = state.base_dir()
    falta = [d for d in ("config", "state", "data") if not os.path.isdir(os.path.join(base, d))]
    if falta:
        if not dry:
            state.ensure_base_dir()
        items.append(("DRY" if dry else "OK", "carpetas", "se crean " + ", ".join(falta) if dry else "creadas " + ", ".join(falta)))
    else:
        items.append(("OK", "carpetas", "config, state y data presentes"))
    if not no_settings:
        en = plugin_enabled()
        if en is None:
            items.append(("INFO", "plugin", f"{PLUGIN_KEY} no figura en los ajustes de usuario de Copilot (instalado a otro nivel o con --plugin-dir)"))
        elif en:
            items.append(("OK", "plugin", f"{PLUGIN_KEY} habilitado"))
        elif dry:
            items.append(("DRY", "plugin", f"se ejecutaría: copilot plugin enable {PLUGIN_KEY}"))
        else:
            try:
                r = subprocess.run([os.environ.get("ARKANA_AGENTIC_COPILOT_BIN") or "copilot", "plugin", "enable", PLUGIN_KEY], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
                ok, why = r.returncode == 0, (r.stderr or r.stdout).strip().splitlines()[:1]
            except (OSError, subprocess.SubprocessError) as e:
                ok, why = False, [str(e)]
            items.append(("OK" if ok else "WARN", "plugin", f"{PLUGIN_KEY} habilitado: reinicia con /restart (o abre una sesión nueva)" if ok
                          else f"no se pudo habilitar ({why[0] if why else 'error'}): ejecuta `copilot plugin enable {PLUGIN_KEY}`"))
    return items


def main(a):
    items = run(getattr(a, "dry_run", False), getattr(a, "no_settings", False))
    for st, i, d in items:
        print(f"{st}|install:{i}|{d}")
    return 1 if any(st == "FAIL" for st, _, _ in items) else 0


if __name__ == "__main__":
    sys.exit(0)
