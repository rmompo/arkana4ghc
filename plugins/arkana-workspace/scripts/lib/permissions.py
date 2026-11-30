#!/usr/bin/env python3
"""Modelo único de permisos R/E/W del workspace para GitHub Copilot CLI (base de `rew-grants` y de la guardia `guard.py`).

Copilot CLI ignora `permissions.*` en los ajustes de usuario y de repo, así que no se genera ningún fichero de permisos: el modelo se calcula en
tiempo de ejecución desde el manifiesto (`core/workspace.json`) y lo aplica el hook `preToolUse` (`guard.py`). Aquí viven el modelo y su presentación.

Modelo:
  · ARKANA: R/E/W sobre sí misma y sobre todos los componentes.
  · Cada componente: R/E/W sobre sí mismo y sobre ARKANA; solo R sobre los demás (con `deny Edit` explícito); no edita los
    componentes anidados dentro de su carpeta (p. ej. app sobre app-web/app-ui: R y `deny Edit`). Un componente `mode: reference` es solo lectura para todos.
  · Para todos: `deny Read+Edit` de `.arkana/.credentials` y `deny Edit` del estado de arkana-agentic (lo escribe agentic.sh).
Reglas de rutas: `Read(//ruta/absoluta[/**])`, `Edit(...)` (cubre `Write`). deny > ask > allow; sin regla = sin opinión (decide el motor de permisos de Copilot).

Uso:  permissions.py <expected|matrix|status|diff> [--component <alias>] [--home <dir>] [--json] [--format text|md]
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "_core"))
sys.path.insert(0, HERE)
from arkana_core import manifest, output  # noqa: E402
import copilot_env  # noqa: E402

TOOLS = ("Read", "Edit", "Write")
LETTER = {"Read": "R", "Edit": "E", "Write": "W"}
RULE_RX = re.compile(r"^(Read|Edit|Write)\((.*)\)$")
HUMAN_DECISIONS = ("plan approve", "approve", "reject", "policy set", "integrate merge", "integrate discard")


# ---------------------------------------------------------------- reglas

def fmt(tool, path, rec=True):
    return f"{tool}(//{path.lstrip('/')}{'/**' if rec else ''})"


def parse(rule):
    """(tool, ruta absoluta, recursiva) o None si no es una regla de ruta."""
    m = RULE_RX.match(rule)
    if not m:
        return None
    tool, raw = m.group(1), m.group(2)
    rec = raw.endswith("/**")
    if rec:
        raw = raw[:-3]
    if not raw.startswith("//"):
        return None
    return tool, os.path.normpath("/" + raw[2:].lstrip("/")), rec


def covers(rule_tool, tool):
    return rule_tool == tool or (tool == "Write" and rule_tool == "Edit")


def decide(rules, tool, path):
    """'deny' | 'ask' | 'allow' | None para (tool, path) con las reglas {'allow','ask','deny'}."""
    path = os.path.normpath(path)
    for kind in ("deny", "ask", "allow"):
        for r in rules.get(kind, []):
            p = parse(r)
            if not p or not covers(p[0], tool):
                continue
            _, base, rec = p
            if path == base or (rec and path.startswith(base.rstrip("/") + "/")):
                return kind
    return None


def cell(rules, path):
    out = ""
    for t in TOOLS:
        d = decide(rules, t, path)
        out += {"allow": LETTER[t], "ask": LETTER[t].lower(), "deny": "x"}.get(d, "·")
    return out


# ---------------------------------------------------------------- destinos y esperado

def destinations(ws):
    """Columnas de la matriz: (nombre, ruta de prueba). Piezas del manifiesto y destinos especiales."""
    st = ws.state
    d = [(a, os.path.join(ws.path(a), "x")) for a in ws.aliases()]
    d += [(".credentials", os.path.join(st, ".credentials")),
          ("agentic-state", os.path.join(st, "arkana-agentic", "x")),
          ("core", os.path.join(st, "core", "x"))]
    return d


def expected(ws, actor):
    """Reglas de `actor`: {'allow': [...], 'deny': [...]} (formato canónico //abs/**)."""
    me = manifest.canon(actor)
    ws.get(me)
    allow, deny = [], []
    nested = set(ws.nested_in(me))
    mine = ws.path(me).rstrip("/") + "/"
    for a in ws.aliases():
        p = ws.path(a)
        if a != me and mine.startswith(p.rstrip("/") + "/"):
            allow.append(fmt("Read", p))            # carpeta que contiene a la mía (app para app-web): solo lectura, sin deny (taparía lo mío)
        elif a in nested or ws.flags(a)["mode"] == "reference":    # un repo de referencia se lee y no se edita, lo mire quien lo mire (también él mismo y ARKANA)
            allow.append(fmt("Read", p)); deny.append(fmt("Edit", p))
        elif a == me or me == "arkana" or a == "arkana":
            allow += [fmt(t, p) for t in TOOLS]
        else:
            allow.append(fmt("Read", p)); deny.append(fmt("Edit", p))
    st = ws.state
    deny += [fmt("Read", os.path.join(st, ".credentials"), False), fmt("Edit", os.path.join(st, ".credentials"), False),
             fmt("Edit", os.path.join(st, "arkana-agentic"))]
    return {"allow": _uniq(allow), "deny": _uniq(deny)}


def _uniq(seq):
    seen, res = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x); res.append(x)
    return res


# ---------------------------------------------------------------- matriz

def matrix(ws, components=None):
    """{actor: {destino: 'REW'|'Rxx'|...}} del modelo."""
    cols = destinations(ws)
    return {actor: {name: cell(expected(ws, actor), probe) for name, probe in cols} for actor in (components or ws.aliases())}


def shown(c):
    """Celda para mostrar: solo las letras concedidas (`Rxx` → `R`, `R··` → `R`, `xxx` → vacío). El --json conserva la cadena completa."""
    return c.replace("x", "").replace("·", "")


def render_matrix(ws, fmt_="text", components=None):
    cols = [n for n, _ in destinations(ws)]
    m = matrix(ws, components)
    if fmt_ == "md":
        out = ["| actor \\ destino | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        out += [f"| {manifest.display(a)} | " + " | ".join(f"`{shown(row[c])}`" if shown(row[c]) else "" for c in cols) + " |" for a, row in m.items()]
        return "\n".join(out) + "\n"
    w = max(len(c) for c in cols + ["actor"]) + 1
    lines = ["actor".ljust(w) + " ".join(c.ljust(max(4, len(c))) for c in cols)]
    lines += [manifest.display(a).ljust(w) + " ".join(shown(row[c]).ljust(max(4, len(c))) for c in cols) for a, row in m.items()]
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------- estado de la guardia

STATUS_OF = {"plugin-desactivado": "FAIL", "hooks-desactivados": "FAIL", "sin-guardia": "FAIL", "sonda": "FAIL"}


def guard_hook_registered():
    """¿El `hooks.json` de este plugin registra `preToolUse`?"""
    try:
        with open(os.path.join(HERE, "..", "..", "hooks", "hooks.json"), encoding="utf-8") as f:
            return bool((json.load(f).get("hooks") or {}).get("preToolUse"))
    except (OSError, ValueError):
        return False


def diff(ws, actor):
    """Problemas de la guardia para `actor`: lista de (tipo, detalle). Vacía = el modelo se aplica.
    Tipos: plugin-desactivado, hooks-desactivados, sin-guardia (el plugin no registra preToolUse) y sonda (la guardia no deniega lo que el modelo prohíbe)."""
    import guard
    items = []
    repo = ws.path(actor)
    if copilot_env.plugin_disabled("arkana-workspace", repo):
        items.append(("plugin-desactivado", "arkana-workspace figura como deshabilitado en los ajustes de Copilot (`copilot plugin enable arkana-workspace@<marketplace>`)"))
    if copilot_env.hooks_disabled(repo):
        items.append(("hooks-desactivados", "`disableAllHooks` está activo: la guardia de permisos no se ejecuta"))
    if not guard_hook_registered():
        items.append(("sin-guardia", "hooks/hooks.json no registra preToolUse"))
    for name, probe in destinations(ws):
        for t in ("Read", "Edit"):
            if decide(expected(ws, actor), t, probe) == "deny" and guard.check_path(ws, actor, "edit" if t == "Edit" else "view", probe)[0] != "deny":
                items.append(("sonda", f"{name}:{t} debería denegarse y la guardia lo deja pasar"))
    return items


def status_report(ws, components=None, skill="rew-grants"):
    rep = output.Report("arkana-workspace", skill)
    for a in (components or ws.aliases()):
        if not os.path.isdir(ws.path(a)):
            rep.add("WARN", f"perm:{a}", "la carpeta no existe", component=a)
            continue
        its = diff(ws, a)
        if not its:
            rep.add("OK", f"perm:{a}", "la guardia de permisos está activa y aplica el modelo", component=a)
        for k, d in its:
            rep.add(STATUS_OF[k], f"perm:{a}:{k}", d, component=a)
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(prog="permissions.py")
    ap.add_argument("cmd", choices=["expected", "matrix", "diff", "status"])
    ap.add_argument("--component", action="append")
    ap.add_argument("--home")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--format", choices=["text", "md"], default="text")
    a = ap.parse_args(argv)
    try:
        ws = manifest.load(os.path.realpath(a.home) if a.home else None)
        comps = [ws.key(c) for c in a.component] if a.component else None
        for c in comps or []:
            ws.get(c)
    except (manifest.ManifestError, KeyError) as e:
        print(f"FAIL|workspace|{e}", file=sys.stderr)
        return 3
    if a.cmd == "expected":
        print(json.dumps({c: expected(ws, c) for c in (comps or ws.aliases())}, indent=2, ensure_ascii=False))
        return 0
    if a.cmd == "matrix":
        if a.json:
            print(json.dumps(matrix(ws, comps), indent=2, ensure_ascii=False))
        else:
            sys.stdout.write(render_matrix(ws, a.format, comps))
        return 0
    rep = status_report(ws, comps)
    sys.stdout.write(rep.render(a.json))
    return rep.exit_code()


if __name__ == "__main__":
    sys.exit(main())
