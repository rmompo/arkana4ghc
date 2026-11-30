#!/usr/bin/env python3
"""install | check | fix de arkana-messaging.

  ops.py check   [--component ALIAS|--all] [--json]
  ops.py install [--dry-run] [--json] [--no-settings]
  ops.py fix     [--dry-run] [--json]

check (solo lectura): almacén, plugin (si los ajustes de Copilot lo deshabilitan de forma explícita) y latido de los hooks (Copilot no da el id de sesión al
proceso: se busca un latido de este componente en los últimos 15 min). `--all` y `--component` se aceptan por compatibilidad con el contrato; no cambian nada.
install (repetible): crea el almacén y, si los ajustes lo tienen deshabilitado, lo habilita con `copilot plugin enable arkana-messaging@arkana` (no se edita
`settings.json` a mano). No escribe nada en los repos: las instrucciones de uso las inyecta el hook de sesión. Tras `install` hay que recargar los plugins de la sesión.
fix: aplica solo lo que `check` marca (almacén, plugin).
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "_core"))
sys.path.insert(0, HERE)
from arkana_core import datafiles, manifest, output  # noqa: E402
import messages as M  # noqa: E402

PLUGIN = "arkana-messaging"
PLUGIN_KEY = PLUGIN + "@arkana"
HEARTBEAT_WINDOW = 15 * 60

def user_settings():
    return os.path.join(os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot"), "settings.json")


def plugin_enabled():
    """True/False si los ajustes lo dicen de forma explícita; None si no hay ajustes o el plugin no figura (instalado sin más, `--plugin-dir`...)."""
    d = datafiles.read_json(user_settings())
    ep = (d or {}).get("enabledPlugins") if isinstance(d, dict) else None
    vals = [v for k, v in (ep or {}).items() if k.split("@")[0] == PLUGIN]
    return None if not vals else any(bool(v) for v in vals)


def heartbeat_ok(store, actor):
    d = os.path.join(store.dir, "sessions")
    best = 0
    for f in os.listdir(d) if os.path.isdir(d) else []:
        hb = datafiles.read_json(os.path.join(d, f), {}) or {}
        if hb.get("actor") == actor:
            best = max(best, os.path.getmtime(os.path.join(d, f)))
    if best and time.time() - best < HEARTBEAT_WINDOW:
        return True, "hay un latido reciente de este componente (los hooks corren)"
    return False, "los hooks no han corrido hace poco"


def findings(ws, home, store, actor):
    """[(id, estado, detalle, arreglo|None)]."""
    res = []
    ok = os.path.isdir(os.path.join(store.dir, "messages"))
    res.append(("almacen", "OK" if ok else "WARN", "almacén de mensajes presente" if ok else "falta el almacén (install lo crea)", "store"))
    en = plugin_enabled()
    res.append(("plugin", "OK" if en else "WARN" if en is False else "INFO",
                "arkana-messaging habilitado" if en else "arkana-messaging está deshabilitado en los ajustes de Copilot (`copilot plugin enable " + PLUGIN_KEY + "`)" if en is False
                else "arkana-messaging no figura en los ajustes de usuario de Copilot (instalado a otro nivel o con --plugin-dir)", "plugin" if en is False else None))
    hb, det = heartbeat_ok(store, actor)
    res.append(("latido", "OK" if hb else "WARN", det + ("" if hb else ": ejecuta /arkana-messaging:install y recarga los plugins"), None))
    return res


def do(cmd, a):
    rep = output.Report("arkana-messaging", cmd)
    home, ws, store, actor = M.ctx()
    dry = getattr(a, "dry_run", False)
    todo = findings(ws, home, store, actor)
    if cmd == "check":
        for i, st, d, _ in todo:
            rep.add(st, i, d)
        return rep
    for i, st, d, fix in todo:
        if cmd == "fix" and st == "OK":
            continue
        if fix == "store" or (cmd == "install" and i == "almacen"):
            if st != "OK" or cmd == "install":
                if not dry:
                    os.makedirs(os.path.join(store.dir, "messages"), exist_ok=True)
                if st != "OK":
                    rep.add("DRY" if dry else "OK", i, "se crea el almacén" if dry else "almacén creado")
        elif i == "plugin" and fix == "plugin" and not a.__dict__.get("no_settings"):
            if dry:
                rep.add("DRY", i, f"se ejecutaría: copilot plugin enable {PLUGIN_KEY}")
                continue
            try:
                r = subprocess.run(["copilot", "plugin", "enable", PLUGIN_KEY], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
                ok = r.returncode == 0
                why = (r.stderr or r.stdout).strip().splitlines()[:1]
            except (OSError, subprocess.SubprocessError) as e:
                ok, why = False, [str(e)]
            rep.add("OK" if ok else "WARN", i, f"{PLUGIN_KEY} habilitado: reinicia con /restart (o abre una sesión nueva)" if ok
                    else f"no se pudo habilitar ({why[0] if why else 'error'}): ejecuta `copilot plugin enable {PLUGIN_KEY}`")
    if cmd == "fix":                                        # lo que `check` marca y `fix` no sabe arreglar se sigue avisando
        hechos = {it["id"] for it in rep.items}
        for i, st, d, _ in todo:
            if st in ("WARN", "FAIL") and i not in hechos:
                rep.add(st, i, f"{d} (sin arreglo automático)")
    if not rep.items:
        rep.add("OK", cmd, "nada que hacer: todo está al día")
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ops.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("check", "install", "fix"):
        p = sub.add_parser(n)
        p.add_argument("--json", action="store_true")
        if n == "check":
            p.add_argument("--component")
            p.add_argument("--all", action="store_true")
        else:
            p.add_argument("--dry-run", dest="dry_run", action="store_true")
            p.add_argument("--no-settings", dest="no_settings", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        rep = do(a.cmd, a)
    except M.MessageError as e:
        rep = output.Report("arkana-messaging", a.cmd).add("FAIL", e.donde, str(e))
        sys.stdout.write(rep.render(a.json))
        return e.cod
    except (OSError, KeyError) as e:
        rep = output.Report("arkana-messaging", a.cmd).add("FAIL", a.cmd, str(e))
    sys.stdout.write(rep.render(a.json))
    return rep.exit_code()


if __name__ == "__main__":
    sys.exit(main())
