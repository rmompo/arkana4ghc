#!/usr/bin/env python3
"""Modelo único de permisos R/E/W del workspace para GitHub Copilot CLI (base de `rew-grants` y de la guardia `guard.py`).

Copilot CLI ignora `permissions.*` en los ajustes de usuario y de repo, así que no se genera ningún fichero de permisos: el modelo se calcula en
tiempo de ejecución desde el manifiesto (`core/workspace.json`) y lo aplica el hook `preToolUse` (`guard.py`). Aquí viven el modelo y su presentación.

Modelo:
  · ARKANA: R/E/W sobre sí misma y sobre todos los componentes.
  · Cada componente: R/E/W sobre sí mismo y sobre ARKANA; solo R sobre los demás (con `deny Edit` explícito); no edita los
    componentes anidados dentro de su carpeta (p. ej. app sobre app-web/app-ui: R y `deny Edit`). Un componente `mode: reference` es solo lectura para todos.
  · Para todos: `deny Read+Edit` de `.arkana/.credentials` y `deny Edit` del estado de arkana-agentic (lo escribe agentic.sh).
  · Grants (`grants` en `core/workspace.json`, solo los gestiona ARKANA): `{actor, target, tools, commit}` suma al actor R/E/W sobre el componente `target` (y los anidados en él);
    sin `commit`, `git add/commit…` sigue denegado en ese repo. Nunca alcanzan credenciales ni agentic-state, ni a un componente `mode: reference`; deny > ask > allow.
Notación de la matriz: letras R/E/W (mayúscula = concedido, minúscula = pregunta) y una `c` minúscula al final si el grant incluye el commit (`REWc`).
Reglas de rutas: `Read(//ruta/absoluta[/**])`, `Edit(...)` (cubre `Write`). deny > ask > allow; sin regla = sin opinión (decide el motor de permisos de Copilot).

Uso:  permissions.py <expected|matrix|status|diff> [--component <alias>] [--home <dir>] [--json] [--format text|md]
      permissions.py grant --actor X --target Y [--tools R,E,W] [--commit] [--dry-run]   (solo desde ARKANA; Edit y Write van juntas)
      permissions.py revoke --actor X --target Y [--dry-run]
      permissions.py grants [--actor X] [--target Y]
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


def effective_grants(ws, actor):
    """Grants de `actor` que tienen efecto: {alias destino: {'tools': [...], 'commit': bool}}. Un grant sobre un componente cubre también los anidados en él.
    No tienen efecto sobre ARKANA, sobre sí mismo, sobre lo anidado en el actor, sobre la carpeta que lo contiene ni sobre un `mode: reference` (siempre solo lectura)."""
    me = manifest.canon(actor)
    res = {}
    if me == "arkana":
        return res
    mine = ws.path(me).rstrip("/") + "/"
    skip = set(ws.nested_in(me))
    for g in ws.data.get("grants", []):
        if manifest.canon(g["actor"]) != me or not ws.has(g["target"]):
            continue
        t = ws.key(g["target"])
        for a in [t] + ws.nested_in(t):
            if a in (me, "arkana") or a in skip or ws.flags(a)["mode"] == "reference" or mine.startswith(ws.path(a).rstrip("/") + "/"):
                continue
            res.setdefault(a, {"tools": list(g["tools"]), "commit": bool(g.get("commit"))})
    return res


def expected(ws, actor):
    """Reglas de `actor`: {'allow': [...], 'deny': [...]} (formato canónico //abs/**)."""
    me = manifest.canon(actor)
    ws.get(me)
    allow, deny = [], []
    nested = set(ws.nested_in(me))
    grants = effective_grants(ws, me)
    mine = ws.path(me).rstrip("/") + "/"
    for a in ws.aliases():
        p = ws.path(a)
        if a != me and mine.startswith(p.rstrip("/") + "/"):
            allow.append(fmt("Read", p))            # carpeta que contiene a la mía (app para app-web): solo lectura, sin deny (taparía lo mío)
        elif a in nested or ws.flags(a)["mode"] == "reference":    # un repo de referencia se lee y no se edita, lo mire quien lo mire (también él mismo y ARKANA)
            allow.append(fmt("Read", p)); deny.append(fmt("Edit", p))
        elif a == me or me == "arkana" or a == "arkana":
            allow += [fmt(t, p) for t in TOOLS]
        elif a in grants and "Edit" in grants[a]["tools"]:
            allow += [fmt(t, p) for t in TOOLS]      # grant: sin el `deny Edit` de los ajenos; sin `commit`, `.git` sigue vedado (la guardia deniega `git add/commit…`)
            if not grants[a]["commit"]:
                deny.append(fmt("Edit", os.path.join(p, ".git")))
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
    """{actor: {destino: 'REW'|'Rxx'|'REWc'|...}} del modelo (`c` = commit concedido por un grant)."""
    cols = destinations(ws)
    res = {}
    for actor in (components or ws.aliases()):
        rules, commit = expected(ws, actor), {a for a, g in effective_grants(ws, actor).items() if g["commit"]}
        res[actor] = {name: cell(rules, probe) + ("c" if name in commit else "") for name, probe in cols}
    return res


def shown(c):
    """Celda para mostrar: solo las letras concedidas (`Rxx` → `R`, `R··` → `R`, `xxx` → vacío; la `c` de commit se conserva). El --json conserva la cadena completa."""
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


# ---------------------------------------------------------------- grants

TOOL_OF = {"R": "Read", "E": "Edit", "W": "Write", "READ": "Read", "EDIT": "Edit", "WRITE": "Write"}


class GrantError(Exception):
    pass


def parse_tools(spec):
    """`R,E,W` → ['Read', 'Edit', 'Write'] en orden canónico. Edit y Write van juntas (Edit cubre Write); Read siempre se incluye."""
    got = {TOOL_OF.get(x.strip().upper()) for x in (spec or "R").split(",") if x.strip()}
    if None in got or not got:
        raise GrantError(f"--tools: valores válidos R, E, W ({spec!r})")
    if got & {"Edit", "Write"}:
        got |= {"Edit", "Write"}
    return [t for t in TOOLS if t in got or t == "Read"]


def grant_entry(g):
    return {"actor": g["actor"], "target": g["target"], "tools": list(g["tools"]), "commit": bool(g.get("commit"))}


def list_grants(ws, actor=None, target=None):
    res = []
    for g in ws.data.get("grants", []):
        if (actor is None or manifest.canon(g["actor"]) == actor) and (target is None or manifest.canon(g["target"]) == target):
            res.append(grant_entry(g))
    return res


def letters(g):
    return "".join(LETTER[t] for t in g["tools"]) + ("c" if g["commit"] else "")


def _save(ws, data, dry):
    import components as C
    path = os.path.join(ws.state, manifest.WORKSPACE_JSON)
    C.save(ws.home, path, data, dry)


def set_grant(ws, actor, target, tools, commit, dry=False):
    """Crea o reemplaza el grant actor→target. Devuelve (estado, entrada): 'added' | 'updated' | 'unchanged'."""
    if ws.owner_of(os.getcwd()) != "arkana":
        raise GrantError("solo ARKANA concede permisos: ejecútalo desde la carpeta de ARKANA")
    ws.get(actor); ws.get(target)
    if "Edit" not in tools and commit:
        raise GrantError("--commit exige Edit (--tools R,E,W)")
    entry = {"actor": actor, "target": target, "tools": tools, "commit": bool(commit)}
    data = json.loads(json.dumps(ws.data))
    cur = data.setdefault("grants", [])
    old = next((g for g in cur if manifest.canon(g["actor"]) == actor and manifest.canon(g["target"]) == target), None)
    if old is not None and grant_entry(old) == entry:
        return "unchanged", entry
    if old is not None:
        cur.remove(old)
    cur.append(entry)
    errs = manifest.validate(data)
    if errs:
        raise GrantError("; ".join(errs[:3]))
    new = manifest.Workspace(ws.home, data, ws.local)
    if target not in effective_grants(new, actor):
        why = "es de referencia (solo lectura)" if new.flags(target)["mode"] == "reference" else "no tiene efecto (el destino es el propio actor o está anidado con él)"
        raise GrantError(f"el grant {actor}→{target} {why}")
    _save(ws, data, dry)
    return ("updated" if old is not None else "added"), entry


def drop_grant(ws, actor, target, dry=False):
    """Quita el grant actor→target. Devuelve 'removed' | 'unchanged'."""
    if ws.owner_of(os.getcwd()) != "arkana":
        raise GrantError("solo ARKANA retira permisos: ejecútalo desde la carpeta de ARKANA")
    ws.get(actor); ws.get(target)
    data = json.loads(json.dumps(ws.data))
    keep = [g for g in data.get("grants", []) if not (manifest.canon(g["actor"]) == actor and manifest.canon(g["target"]) == target)]
    if len(keep) == len(data.get("grants", [])):
        return "unchanged"
    if keep:
        data["grants"] = keep
    else:
        data.pop("grants", None)
    _save(ws, data, dry)
    return "removed"


def grants_cmd(ws, a):
    actor, target = ws.key(a.actor) if a.actor else None, ws.key(a.target) if a.target else None
    for x in (actor, target):
        if x:
            ws.get(x)
    if a.cmd == "grants":
        rows = list_grants(ws, actor, target)
        if a.json:
            print(json.dumps({"grants": rows}, indent=2, ensure_ascii=False))
        else:
            sys.stdout.write("".join(f"{manifest.display(g['actor'])} → {manifest.display(g['target'])}  {letters(g)}\n" for g in rows) or "sin grants\n")
        return 0
    if not (actor and target):
        raise GrantError("--actor y --target son obligatorios")
    if a.cmd == "grant":
        status, entry = set_grant(ws, actor, target, parse_tools(a.tools), a.commit, a.dry_run)
        out = {"status": status, "dry_run": a.dry_run, "grant": entry}
        text = f"{status}: {manifest.display(actor)} → {manifest.display(target)}  {letters(entry)}" + (" (dry-run)" if a.dry_run else "")
    else:
        status = drop_grant(ws, actor, target, a.dry_run)
        out = {"status": status, "dry_run": a.dry_run, "actor": actor, "target": target}
        text = f"{status}: {manifest.display(actor)} → {manifest.display(target)}" + (" (dry-run)" if a.dry_run else "")
    print(json.dumps(out, indent=2, ensure_ascii=False) if a.json else text)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="permissions.py")
    ap.add_argument("cmd", choices=["expected", "matrix", "diff", "status", "grant", "revoke", "grants"])
    ap.add_argument("--actor")
    ap.add_argument("--target")
    ap.add_argument("--tools")
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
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
    if a.cmd in ("grant", "revoke", "grants"):
        try:
            return grants_cmd(ws, a)
        except (GrantError, KeyError, ValueError) as e:
            print(f"FAIL|grants|{e}", file=sys.stderr)
            return 2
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
