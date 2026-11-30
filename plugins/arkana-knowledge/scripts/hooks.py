#!/usr/bin/env python3
"""Hooks de arkana-knowledge para GitHub Copilot CLI: avisan de documentos nuevos en `arkana-incoming/`. Solo lectura local (sin git ni red); un error nunca rompe la sesión.

  hooks.py session-start | prompt-submit | pre-compact        (el evento llega por stdin como JSON camelCase)

- sessionStart: si ya hay ficheros esperando en `arkana-incoming/`, lo avisa una vez.
- userPromptSubmitted: una sola línea con lo pendiente, y solo cuando hay más que lo ya avisado en esa sesión. Cubre también el `sessionStart` perezoso de las sesiones interactivas y
  los ficheros que llegan a media sesión: Copilot no tiene `FileChanged`/`watchPaths`, así que se vuelve a mirar la carpeta en cada prompt (sin watchers ni demonios).
- preCompact: olvida lo avisado, para que el siguiente prompt repita el aviso si sigue habiendo ficheros (el contexto compactado puede haberlo perdido).
Nada de esto ingiere: ingerir exige criterio (conocimiento o documento, a qué componente) y lo hace `/arkana-knowledge:ingest` con la persona usuaria.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "_core"))
from arkana_core import datafiles, locate  # noqa: E402

INCOMING = "arkana-incoming"
NOTICE = ("[arkana-knowledge] {n} documento(s) esperan en arkana-incoming/. Propón ingerirlos con /arkana-knowledge:ingest "
          "(decidir si es conocimiento o documento, a qué componentes afecta y resumirlo); no los ingieras sin la persona usuaria.")


def event():
    try:
        return json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return {}


def home_of(ev):
    if os.environ.get("ARKANA_WORKER") == "1":
        return None
    try:
        home = locate.find_home(ev.get("cwd"))
    except Exception:
        return None
    return home if home and os.path.isdir(os.path.join(home, INCOMING)) else None


def waiting(home):
    d = os.path.join(home, INCOMING)
    out = []
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        out += [os.path.join(root, f) for f in files if not f.startswith(".")]
    return sorted(out)


def sid(ev):
    return "".join(c for c in str(ev.get("sessionId") or "sin-sesion") if c.isalnum() or c in "-_")[:80] or "sin-sesion"


def notified_path(home, ev):
    return os.path.join(locate.state_dir(home), "arkana-knowledge", "sessions", sid(ev) + ".json")


def say(text):
    print(json.dumps({"additionalContext": text}, ensure_ascii=False))


def session_start(ev, home):
    n = len(waiting(home))
    datafiles.atomic_write_json(notified_path(home, ev), {"avisados": n})
    if n:
        say(NOTICE.format(n=n))


def prompt_submit(ev, home):
    n = len(waiting(home))
    f = notified_path(home, ev)
    ya = (datafiles.read_json(f, {}) or {}).get("avisados", 0)
    if n > ya:
        datafiles.atomic_write_json(f, {"avisados": n})
        say(NOTICE.format(n=n))
    elif n == 0 and ya:
        datafiles.atomic_write_json(f, {"avisados": 0})


def pre_compact(ev, home):
    datafiles.atomic_write_json(notified_path(home, ev), {"avisados": 0})


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        ev = event()
        home = home_of(ev)
        if home:
            {"session-start": session_start, "prompt-submit": prompt_submit, "pre-compact": pre_compact}.get(cmd, lambda *a: None)(ev, home)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
