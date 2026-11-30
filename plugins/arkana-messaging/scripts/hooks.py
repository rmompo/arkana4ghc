#!/usr/bin/env python3
"""Hooks de arkana-messaging para GitHub Copilot CLI: sessionStart, userPromptSubmitted, preCompact y agentStop. Solo lectura local: sin git ni red.

  hooks.py session-start | prompt-submit | pre-compact | stop        (el evento llega por stdin como JSON camelCase)

- Nunca hacen nada dentro de un worker (`ARKANA_WORKER=1`), fuera de un workspace o si el cwd no es de ningún componente.
- Leen el índice local pequeño (state/index.json) y, solo de lo que van a inyectar, el mensaje completo. Nada de git ni de red.
- Inyección completa (GUIDE, mensajes sin leer, directrices vigentes y recordatorio de lo abierto): en `sessionStart` y, como `sessionStart` es perezoso en interactivo y no se
  repite tras compactar, también en el primer `userPromptSubmitted` de una sesión sin inyección y en el primero tras `preCompact` (que solo deja una marca). En el resto de prompts, solo lo nuevo sin leer.
- `agentStop`: bloquea UNA sola vez por mensaje (y nunca si `stop_hook_active`) y solo si queda sin leer algo de prioridad alta, una tarea o una pregunta.
- Un mensaje está `leído` cuando se inyectó completo o se recuperó con `get --detail`. Si no cabe, se da asunto + id y `get --detail <id>`.
- Salida: solo `{"additionalContext": ...}` plano o `{"decision": "block", "reason": ...}` (Copilot no tiene `systemMessage`: el usuario no ve ninguna línea resumen).
- Cada ejecución escribe un latido en state/sessions/<sessionId>.json (lo usa `check`). Cualquier error se traga: un hook nunca rompe la sesión.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
import messages as M  # noqa: E402
from arkana_core import datafiles  # noqa: E402

MAX_ONE, MAX_TOTAL = 1500, 6000
GUIDE = """[arkana-messaging] Mensajería de Arkana
- Los mensajes sin leer para este componente llegan **inyectados** al abrir la sesión y en cada prompt. Propón al usuario atenderlos; nunca los des por hechos ni cierres nada sin su confirmación. Lo pendiente: `/arkana-messaging:get --pending`.
- Al terminar una tarea, revisión o pregunta, propón cerrarla con `/arkana-messaging:put --done <id> --result "..."`. Nunca incluyas credenciales ni datos personales en un mensaje."""
SESSIONS_KEEP_DAYS = 14


def sid(ev):
    return "".join(c for c in str(ev.get("sessionId") or "sin-sesion") if c.isalnum() or c in "-_")[:80] or "sin-sesion"


def heartbeat(store, ev, actor, name, reminded=None, extra=None):
    f = os.path.join(store.dir, "sessions", sid(ev) + ".json")
    cur = datafiles.read_json(f, {}) or {}
    cur.update(ts=M.iso(), event=name, actor=actor)
    cur.update(extra or {})
    if reminded is not None:
        cur["reminded"] = sorted(set(cur.get("reminded", [])) | set(reminded))
    datafiles.atomic_write_json(f, cur)
    return cur


def prune(store):
    import time
    d = os.path.join(store.dir, "sessions")
    lim = time.time() - SESSIONS_KEEP_DAYS * 86400
    for f in os.listdir(d) if os.path.isdir(d) else []:
        p = os.path.join(d, f)
        try:
            if os.path.getmtime(p) < lim:
                os.remove(p)
        except OSError:
            pass


def index(store):
    idx = datafiles.read_json(store.index_file)
    if not isinstance(idx, dict) or "messages" not in idx:
        idx = {"messages": {}}
        if os.path.isdir(store.msgs):
            store.reindex()
            idx = datafiles.read_json(store.index_file, {"messages": {}})
    return idx["messages"]


def unread(idx, store, actor, ws=None):
    seen = M.read_ids(store, actor)
    res = [dict(v, id=i) for i, v in idx.items()
           if i not in seen and v.get("estado") not in M.HIDDEN and v.get("de") != actor and M.is_recipient(v, actor, ws)
           and v.get("vigencia") != "propuesto"]
    return sorted(res, key=lambda m: (m.get("prioridad") != "high", m.get("fecha", ""), m["id"]))


def open_for(idx, actor, ws=None):
    """Tareas, revisiones y preguntas (de una vez) que este componente aún no ha confirmado."""
    return sorted([dict(v, id=i) for i, v in idx.items() if v.get("tipo") != "notice" and v.get("repeticion") != "repeat" and v.get("estado") == "open"
                   and M.is_recipient(v, actor, ws) and actor not in (v.get("confirmaciones") or {})], key=lambda m: m["id"])


def repeat_for(idx, actor, ws=None):
    """Directrices (repeat) vigentes para este componente."""
    return sorted([dict(v, id=i) for i, v in idx.items() if v.get("repeticion") == "repeat" and v.get("vigencia", "vigente") == "vigente"
                   and v.get("estado") not in M.HIDDEN and v.get("de") != actor and M.is_recipient(v, actor, ws)], key=lambda m: m["id"])


def one_line(m):
    return f"{m['id']} · {m['tipo']}{' · ALTA' if m.get('prioridad') == 'high' else ''} · {m['de']}→{','.join(m['para'])} · {M.shorten(m['asunto'], 80)}"


def full_text(store, m):
    d = store.load(m["id"])
    if not d:
        return None
    t = one_line(d)
    if d.get("cuerpo"):
        t += "\n" + d["cuerpo"]
    for lab, k in (("Instrucciones", "instrucciones"), ("Criterios", "criterios")):
        if d.get(k):
            t += f"\n{lab}:\n" + "\n".join(f"- {x}" for x in d[k])
    return t


def render(store, actor, new, reminders, directivas=()):
    """-> (texto|None, ids inyectados completos)."""
    parts, injected, used = [], [], 0
    short = []
    for m in new:
        t = full_text(store, m)
        if t is not None and len(t) <= MAX_ONE and used + len(t) <= MAX_TOTAL:
            parts.append(t)
            injected.append(m["id"])
            used += len(t)
        else:
            short.append(f"- {one_line(m)} → /arkana-messaging:get --detail {m['id']}")
    out = []
    if parts or short:
        out.append(f"[arkana-messaging] Mensajes sin leer para {M.manifest.display(actor)} ({len(new)}). Propón al usuario atenderlos; no los des por hecho "
                   "ni cierres nada sin su confirmación.")
        out += ["", *[f"--- {p}" for p in parts]] if parts else []
        if short:
            out += ["", "Demasiado largos para inyectarlos (consúltalos con get):", *short]
    dirs = [m for m in directivas if m["id"] not in injected]
    if dirs:
        out += ["", f"[arkana-messaging] Directrices vigentes para {M.manifest.display(actor)} (repeat: aplícalas siempre):",
                *[f"- {one_line(m)} → /arkana-messaging:get --detail {m['id']}" for m in dirs]]
    pend = [m for m in reminders if m["id"] not in injected]
    if pend:
        out += ["", f"[arkana-messaging] Siguen abiertos para {M.manifest.display(actor)}:", *[f"- {one_line(m)}" for m in pend]]
    return ("\n".join(out).strip() or None), injected


def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False))


def main(argv):
    if os.environ.get("ARKANA_WORKER") == "1" or len(argv) < 2:
        return 0
    name = argv[1]
    try:
        ev = json.loads(sys.stdin.read() or "{}")
        home, ws, store, actor = M.ctx(ev.get("cwd") or None)
    except Exception:
        return 0
    try:
        idx = index(store)
        sess = heartbeat(store, ev, actor, name)
        if name == "pre-compact":
            heartbeat(store, ev, actor, name, extra={"reinject": True})
        elif name in ("session-start", "prompt-submit"):
            full = name == "session-start" or not sess.get("started") or bool(sess.get("reinject"))
            new = unread(idx, store, actor, ws)
            text, injected = render(store, actor, new, open_for(idx, actor, ws) if full else [], repeat_for(idx, actor, ws) if full else [])
            if injected:
                M.mark_read(store, actor, injected)
            if name == "session-start":
                prune(store)
            heartbeat(store, ev, actor, name, extra={"started": True, "reinject": False})
            if full:                                                # las instrucciones de uso viajan con el hook, no en ningún fichero del repo
                text = GUIDE + ("\n\n" + text if text else "")
            if text:
                emit({"additionalContext": text})
        elif name == "stop" and not (ev.get("stop_hook_active") or ev.get("stopHookActive")):
            reminded = set(sess.get("reminded", []))
            urgent = [m for m in unread(idx, store, actor, ws) if m["id"] not in reminded and (m.get("prioridad") == "high" or m.get("tipo") in ("task", "question"))]
            if urgent:
                heartbeat(store, ev, actor, name, reminded=[m["id"] for m in urgent])
                emit({"decision": "block", "reason": "Hay mensajes sin leer de prioridad alta, tareas o preguntas para este componente. Ejecuta "
                      "/arkana-messaging:get --pending y propón al usuario atenderlos:\n" + "\n".join(f"- {one_line(m)}" for m in urgent)})
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
