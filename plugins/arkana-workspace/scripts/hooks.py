#!/usr/bin/env python3
"""Hooks de Arkana para GitHub Copilot CLI. Solo local, sin red. Subcomandos (el evento llega por stdin en JSON camelCase):

  session-start  (`sessionStart`)         inyecta las directrices de la pieza cuyo cwd contiene la sesión (y el aviso de layout) con `additionalContext`.
  prompt         (`userPromptSubmitted`)  reinyecta las directrices si la sesión no las tiene (no se vio `sessionStart`) o tras una compactación.
  pre-compact    (`preCompact`)           marca la sesión para reinyectar en el siguiente prompt (D-09).
  pre-tool-use   (`preToolUse`)           guardia de permisos (`lib/guard.py`): deniega lo que el modelo R/E/W prohíbe.
  brief [--home DIR]                      imprime el BRIEF a demanda (skill `brief`); siempre, aunque no haya nada pendiente.

Las directrices y el estado de sesión no hacen nada dentro de un worker (`ARKANA_WORKER=1`) ni fuera de un workspace; la guardia sí se aplica en los workers.
Salvo la guardia (D-23: ante un error interno deniega escrituras y shell), nunca falla ni escribe en stderr.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "_core"))
sys.path.insert(0, os.path.join(HERE, "lib"))
from arkana_core import locate, manifest  # noqa: E402
import brief as brief_mod  # noqa: E402
import copilot_env  # noqa: E402
import directives  # noqa: E402

SESSION_TTL = 14 * 24 * 3600


# ---------------------------------------------------------------- estado de sesión (D-09)

def sessions_dir():
    return os.path.join(copilot_env.plugin_data_dir(), "sessions")


def session_file(ev):
    sid = re.sub(r"[^A-Za-z0-9_.-]", "_", str(ev.get("sessionId") or ""))[:80].strip(".")
    return os.path.join(sessions_dir(), sid + ".json") if sid else None


def load_session(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_session(path, state):
    """Guarda el estado de la sesión y poda los de más de 14 días. Los fallos de disco se ignoran: sin estado se reinyecta, que es lo seguro."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f)
        now = time.time()
        for n in os.listdir(os.path.dirname(path)):
            p = os.path.join(os.path.dirname(path), n)
            if n.endswith(".json") and now - os.path.getmtime(p) > SESSION_TTL:
                os.remove(p)
    except OSError:
        pass


# ---------------------------------------------------------------- contexto

def context_for(ev):
    """Texto a inyectar (directrices + aviso de layout) o ''. Vacío fuera de un workspace o de una pieza."""
    cwd = ev.get("cwd") or os.getcwd()
    home = locate.find_home(cwd)
    if not home:
        return ""
    ws = manifest.load(home)
    actor = ws.owner_of(cwd)
    text = directives.render(ws, actor) if actor else ""
    aviso = brief_mod.layout_notice(home)
    return (aviso + ("\n\n" + text if text else "\n")) if aviso else text


def emit(text):
    if text:
        sys.stdout.write(json.dumps({"additionalContext": text}, ensure_ascii=False))


def cmd_session_start(ev):
    if os.environ.get("ARKANA_WORKER") == "1":
        return 0
    text = context_for(ev)
    path = session_file(ev)
    if path:
        save_session(path, {"injected": bool(text), "reinject": False})
    emit(text)
    return 0


def cmd_prompt(ev):
    if os.environ.get("ARKANA_WORKER") == "1":
        return 0
    path = session_file(ev)
    st = load_session(path) if path else {}
    if st.get("injected") and not st.get("reinject"):
        return 0
    text = context_for(ev)
    if path:
        save_session(path, {"injected": True, "reinject": False})
    emit(text)
    return 0


def cmd_pre_compact(ev):
    path = session_file(ev)
    if path and not os.environ.get("ARKANA_WORKER") == "1":
        st = load_session(path)
        st["reinject"] = True
        save_session(path, st)
    return 0


# ---------------------------------------------------------------- guardia

def log_guard_error(exc):
    try:
        d = copilot_env.plugin_data_dir()
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "guard-errors.log"), "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {type(exc).__name__}: {exc}\n")
    except OSError:
        pass


FALLBACK_READS = {"view", "glob", "grep", "rg", "read", "read_file", "list_dir", "ls", "search"}   # si no se puede ni importar la guardia


def cmd_pre_tool_use(ev):
    """Guardia de permisos. Sin workspace no opina. Error interno: deniega escrituras y shell, deja pasar las lecturas (D-23)."""
    tool = ev.get("toolName")
    guard = None
    try:
        import guard
        if ev.get("__invalid__"):
            raise ValueError("payload del hook no es JSON válido")
        cwd = ev.get("cwd") or os.getcwd()
        home = locate.find_home(cwd)
        if not home:
            return 0
        ws = manifest.load(home)
        actor = ws.owner_of(cwd)
        args = ev.get("toolArgs")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {}
        decision, reason = guard.decide_tool(ws, actor, cwd, tool, args if isinstance(args, dict) else {})
    except Exception as exc:
        log_guard_error(exc)
        if ev.get("__invalid__"):
            kind = "write"      # sin saber qué herramienta es, no se deja pasar
        elif guard:
            kind = guard.classify(tool)
        else:
            kind = "read" if str(tool or "").lower() in FALLBACK_READS else "write"
        if kind in ("write", "shell"):
            sys.stdout.write(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": "Arkana: error interno de la política de permisos; revisa el hook (guard-errors.log)."},
                                        ensure_ascii=False))
        return 0
    if decision:
        sys.stdout.write(json.dumps({"permissionDecision": decision, "permissionDecisionReason": reason}, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------- brief a demanda

def cmd_brief(argv):
    home = None
    if "--home" in argv:
        home = os.path.realpath(argv[argv.index("--home") + 1]) if argv.index("--home") + 1 < len(argv) else None
    home = home or locate.find_home()
    if not home:
        print("FAIL|workspace|no se encontró un workspace de Arkana (usa --home o ejecuta dentro de uno)", file=sys.stderr)
        return 3
    try:
        _ws, text = brief_mod.compose(home, force=True)
    except manifest.ManifestError as e:
        print(f"FAIL|workspace|{e}", file=sys.stderr)
        return 3
    sys.stdout.write(text or "")
    return 0


EVENTS = {"session-start": cmd_session_start, "prompt": cmd_prompt, "pre-compact": cmd_pre_compact, "pre-tool-use": cmd_pre_tool_use}


def main(argv):
    sub = argv[1] if len(argv) > 1 else ""
    if sub == "brief":
        return cmd_brief(argv[2:])
    fn = EVENTS.get(sub)
    if not fn:
        return 0
    try:
        ev = json.loads(sys.stdin.read() or "{}")
        ev = ev if isinstance(ev, dict) else {}
    except ValueError:
        ev = {"__invalid__": True}
    try:
        return fn(ev)
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
