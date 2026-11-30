#!/usr/bin/env python3
"""Hooks de arkana-statusline para GitHub Copilot CLI (`sessionStart` y `userPromptSubmitted`). Solo local, rápidos y sin red.

1. Recuperación del hueco (en los dos eventos): si hay un despachador instalado y otra herramienta pisó la `statusLine` de usuario, la deja como proveedor y recoloca el
   despachador (`ops.reclaim`), para que la jerarquía de Arkana mande aunque la otra herramienta no la conozca. Copilot no tiene `SessionStart(clear)` y `sessionStart` es perezoso en
   interactivo: por eso se mira también en cada prompt. Se desactiva con `/arkana-statusline:provider auto off`. Copilot no tiene `systemMessage`: el aviso viaja en `additionalContext`.
2. Pregunta por componente (una vez por sesión, en el primer evento): al abrir Copilot en un COMPONENTE gobernado por ARKANA sin elección guardada, pide al modelo que pregunte a la
   persona usuaria qué statusline quiere ver ahí (un hook no puede preguntar: inyecta la instrucción y la respuesta se guarda con `/arkana-statusline:choose`).
   En la carpeta de ARKANA no pregunta (siempre se ve la de Arkana) y fuera de ARKANA tampoco.

Salida: `{"additionalContext": "..."}` plano. Nunca hace nada dentro de un worker (`ARKANA_WORKER=1`) y cualquier error se traga: un hook nunca rompe la sesión."""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
KEEP_DAYS = 14


def asked_dir(home):
    base = os.environ.get("ARKANA_STATUSLINE_DIR") or os.path.join(home, ".arkana", "arkana-statusline")
    return os.path.join(base, "state", "asked")


def mark_asked(home, sid):
    """True si es la primera vez que esta sesión pregunta (y lo anota); False si ya se preguntó. Purga las marcas de más de 14 días."""
    d = asked_dir(home)
    os.makedirs(d, mode=0o700, exist_ok=True)
    lim = time.time() - KEEP_DAYS * 86400
    for f in os.listdir(d):
        try:
            if os.path.getmtime(os.path.join(d, f)) < lim:
                os.remove(os.path.join(d, f))
        except OSError:
            pass
    try:
        fd = os.open(os.path.join(d, sid), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    os.close(fd)
    return True


def main(argv):
    if os.environ.get("ARKANA_WORKER") == "1":
        return 0
    try:
        ev = json.loads(sys.stdin.read() or "{}")
        import ops
        dispatch = ops.dispatch
        textos = []
        cambio, msg = ops.reclaim()
        if cambio:
            textos.append("[ARKANA statusline] " + msg + ". Mention it briefly to the user.")
        sid = re.sub(r"[^A-Za-z0-9_-]", "", str(ev.get("sessionId") or ""))[:80]
        if sid and ops.is_ours(ops.status_line()):
            home, owner = dispatch.context({"cwd": ev.get("cwd") or os.getcwd()})
            if home and owner not in (None, "arkana") and not dispatch.load_prefs()["components"].get(dispatch.choice_key(home, owner)) and mark_asked(home, sid):
                textos.append(
                    f"[ARKANA statusline] This folder is the component '{owner}' of an Arkana workspace and no statusline choice is stored for it yet. "
                    "Before anything else, ask the user (ask_user) whether to see the Arkana statusline here or the one already configured, then run "
                    f"/arkana-statusline:choose with --component {owner} and --use arkana or --use other, as they answer. If you cannot ask the user (non-interactive run), skip it.")
        if textos:
            sys.stdout.write(json.dumps({"additionalContext": "\n\n".join(textos)}, ensure_ascii=False))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
