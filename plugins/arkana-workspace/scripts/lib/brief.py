#!/usr/bin/env python3
"""BRIEF de Arkana a demanda (`/arkana-workspace:brief`). Solo local: git local, sin red.

En Copilot CLI los hooks no pueden mostrar texto a la persona usuaria al abrir la sesión (D-08), así que el BRIEF ya no sale solo: se pide con la skill `brief`
o con `python3 hooks.py brief`. Secciones, por este orden: QUICK START, MESSAGING, TODOS, NOTES, GIT y ORCHESTRATION.
"""
import concurrent.futures
import datetime
import os
import re

from arkana_core import datafiles, locate, manifest, project
import gitstate

PRIO = {"critical": 0, "high": 1, "medium": 2, "normal": 2, "low": 3}      # `normal` = valor antiguo de medium
TODO_ACTIVE = ("pending", "open", "in-progress", "paused", "blocked")             # `open` = valor antiguo de pending
QS_WIDTH = 25                                                                    # ancho de la columna de comandos del QUICK START


def git_pending(ws, aliases):
    """[(alias, rama)] de los componentes con cambios o commits sin subir, en el orden del manifiesto."""
    def one(a):
        p = ws.path(a)
        return a, (gitstate.state(p, ws.flags(a)["watch"], ws.flags(a)["ref"] or None) if os.path.isdir(p) else None)
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(aliases) or 1)) as ex:
        res = list(ex.map(one, aliases))
    return [(manifest.display(a), s["branch"]) for a, s in res if s is not None and not s["clean"]]


def active_plan(st):
    base = os.path.join(st, "arkana-agentic", "state")
    try:
        with open(os.path.join(base, "actual"), encoding="utf-8") as f:
            pid = f.read().strip()
    except OSError:
        return None
    pl = datafiles.read_json(os.path.join(base, "planes", pid, "plan.json"))
    if not isinstance(pl, dict) or pl.get("estado") in ("completado", "archivado", "cancelado"):
        return None
    c = pl.get("contadores") or {}
    gasto = c.get("gasto_credits")
    return f"plan {pid} ({pl.get('estado')}{', ' + format(gasto, '.2f') + ' credits' if isinstance(gasto, (int, float)) else ''})"


def is_recipient(m, actor):
    """Como messages.is_recipient sin importar messaging: `destinatarios` (o `para` en mensajes antiguos); un repeat a `all` es de alcance vivo."""
    if m.get("repeticion") == "repeat" and "all" in (m.get("para") or []):
        return actor != m.get("de")
    return actor in (m.get("destinatarios") or m.get("para") or [])


def message_counts(st, actor):
    """(tareas, repeat, avisos sin leer) de `actor`: tareas = task/review/question de una vez, abiertas, dirigidas a él y sin confirmar;
    repeat = directrices permanentes vigentes (no propuestas) que le alcanzan; avisos = notices sin leer. Sin borrados ni reconciliados ni propios."""
    idx = (datafiles.read_json(os.path.join(st, "arkana-messaging", "state", "index.json"), {}) or {}).get("messages", {})
    seen = (datafiles.read_json(os.path.join(st, "arkana-messaging", "state", "read", f"{actor}.json"), {}) or {}).get("ids", {})
    tasks = reps = notes = 0
    for i, m in idx.items():
        if m.get("estado") in ("deleted", "reconciled") or m.get("de") == actor or not is_recipient(m, actor):
            continue
        if m.get("repeticion") == "repeat":
            reps += m.get("vigencia") != "propuesto"
        elif m.get("tipo") == "notice":
            notes += i not in seen
        else:
            tasks += m.get("estado") == "open" and actor not in (m.get("confirmaciones") or {})
    return tasks, reps, notes


def messaging_pending(st, aliases):
    """[(alias, tareas, repeat, avisos)] de los componentes con algo en mensajería."""
    return [(manifest.display(a), *c) for a in aliases for c in [message_counts(st, a)] if any(c)]


def todo_pending(st):
    """Tareas activas de arkana-todo, por prioridad, vencimiento e id: [(id, título, prioridad, vence, componente, vencida, estado)]. Lectura local; los datos raros se ignoran."""
    d = datafiles.read_json(os.path.join(st, "arkana-todo", "todos.json"), {}) or {}
    hoy = datetime.date.today().isoformat()
    res = []
    for t in d.get("tareas", []) if isinstance(d, dict) else []:
        if not isinstance(t, dict) or t.get("estado") not in TODO_ACTIVE or not t.get("titulo"):
            continue
        vence = str(t.get("vence") or "")
        cv = t.get("componente")                                                # texto (versiones anteriores) o lista de alias; en la tupla va como «a,b»
        comps = ",".join(x for x in (cv if isinstance(cv, list) else [cv]) if isinstance(x, str) and x)
        prio = str(t.get("prioridad") or "medium")
        prio = "medium" if prio == "normal" else prio
        res.append((str(t.get("id", "")), str(t["titulo"]), prio, vence, comps, bool(vence) and vence < hoy, str(t["estado"])))
    return sorted(res, key=lambda r: (PRIO.get(r[2], 2), r[3] or "9999", r[0]))


def note_pending(st):
    """Notas activas de arkana-note, las modificadas más recientemente primero: [(id, título, componente)]. Lectura local; los datos raros se ignoran."""
    d = datafiles.read_json(os.path.join(st, "arkana-note", "notes.json"), {}) or {}
    res = []
    for n in d.get("notas", []) if isinstance(d, dict) else []:
        if not isinstance(n, dict) or n.get("estado") != "active" or not n.get("titulo"):
            continue
        cv = n.get("componente")
        comps = ",".join(x for x in (cv if isinstance(cv, list) else [cv]) if isinstance(x, str) and x)
        res.append((str(n.get("modificada") or ""), str(n.get("id", "")), str(n["titulo"]), comps))
    return [(i, t, c) for _, i, t, c in sorted(res, reverse=True)]


def show_comps(comp):
    """«a,b» → `A, B` (alias en MAYÚSCULAS); sin componentes o `*` → `*`."""
    cs = [c for c in str(comp or "").split(",") if c not in ("", "all")]
    return ", ".join(c if c == "*" else manifest.display(c) for c in cs) or "*"


def ref_id(v):
    """Referencia de una tarea (`AT-014`) o de una nota (`AN-023`), en mayúsculas; el formato anterior (`t-014`, `n-023`) se muestra con el nuevo prefijo."""
    s = str(v).strip().upper()
    m = re.match(r"^A?([TN])-(\d+)$", s)
    return f"A{m.group(1)}-{int(m.group(2)):03d}" if m else s


def note_line(i, n):
    id_, titulo, comp = n
    return f"{i}. [{ref_id(id_)}] ({show_comps(comp)}) {titulo}"


def statusline_installed():
    """¿`statusLine` de ~/.copilot/settings.json apunta a arkana-statusline? Lectura local barata."""
    import copilot_env
    cfg = copilot_env.read_jsonc(os.path.join(copilot_env.copilot_home(), "settings.json")) or {}
    sl = cfg.get("statusLine") if isinstance(cfg, dict) else None
    return "arkana-statusline" in str((sl or {}).get("command", "")) if isinstance(sl, dict) else False


def todo_line(i, t):
    id_, titulo, prio, vence, comp, vencida, estado = t
    extra = [prio, show_comps(comp)]
    if estado not in ("pending", "open"):
        extra.append(estado)
    if vence:
        extra.append(("⚠ vencida " if vencida else "vence ") + vence)
    return f"{i}. [{ref_id(id_)}] ({', '.join(extra)}) {titulo}"


def qs_line(cmd, desc):
    return f"- {cmd:<{QS_WIDTH}} - {desc}"


def brief(git, msgs, plan, todos=(), notes=(), force=False):
    """Texto del BRIEF, o None si no hay nada pendiente (salvo `force`, que lo da siempre aunque solo lleve el QUICK START)."""
    if not (git or msgs or plan or todos or notes or force):
        return None
    qs = []                                                                      # primero la puesta a punto (config → check → fix), luego el trabajo del día
    if not statusline_installed():
        qs.append(qs_line("/arkana-statusline:install", "show the Arkana status bar (git, plan, cost, usage)"))
    qs += [qs_line("/arkana-workspace:config", "set tool versions"),
           qs_line("/arkana-workspace:check", "diagnose the workspace and the environment"),
           qs_line("/arkana-workspace:fix", "repair what check reports, step by step")]
    if msgs:
        qs.append(qs_line("/arkana-messaging:query --unread", "list what is waiting for this component"))
    qs.append(qs_line("/arkana-workspace:sync", "fetch the remotes so the commits to pull (⇣) are up to date"))
    if git:
        qs.append(qs_line("/arkana-workspace:status", "git state of every component"))
    if plan:
        qs.append(qs_line("/arkana-agentic:status", "progress and cost of the active plan"))
    if todos:
        qs.append(qs_line("/arkana-todo:list", "active tasks grouped by status, with priority and due date"))
    if notes:
        qs.append(qs_line("/arkana-note:list", "your notes (add one with /arkana-note:add)"))
    qs.append(qs_line("/arkana-knowledge:ingest", "turn what is waiting in arkana-incoming/ into notes and documents"))
    qs.append(qs_line("/arkana-evolve:check", "check whether this installation needs migrations"))
    titulo = " [ARKANA] BRIEF "
    caja = "*" * 40
    out = ["", caja, "*" * ((40 - len(titulo)) // 2) + titulo + "*" * (40 - len(titulo) - (40 - len(titulo)) // 2), caja, "", "### QUICK START", *qs]
    if msgs:
        out += ["", "### MESSAGING", *[f"{i}. {a} ({', '.join(x for x in (f'{t} tasks' if t else '', f'{r} repeat' if r else '', f'{n} unread notices' if n else '') if x)})"
                                         for i, (a, t, r, n) in enumerate(msgs, 1)]]
    if todos:
        out += ["", "### TODOS", *[todo_line(i, t) for i, t in enumerate(todos, 1)]]
    if notes:
        out += ["", "### NOTES", *[note_line(i, n) for i, n in enumerate(notes, 1)]]
    if git:
        out += ["", "### GIT (pending)", *[f"{i}. {a} ({b})" for i, (a, b) in enumerate(git, 1)]]
    if plan:
        out += ["", "### ORCHESTRATION", f"- {plan}"]
    return "\n".join(out + [""])


def layout_notice(home):
    """Aviso si la instalación está por detrás o por delante del layout del repo; '' si está al día."""
    have = project.layout(home)
    if have < project.LAYOUT_REQUIRED:
        return f"[ARKANA] ⚠ Instalación en layout {have}; esta versión necesita {project.LAYOUT_REQUIRED}. Ejecuta /arkana-evolve:apply."
    if have > project.LAYOUT_KNOWN:
        return (f"[ARKANA] ⚠ El repo está en layout {have} y esta instalación solo conoce hasta {project.LAYOUT_KNOWN}: "
                "actualiza el plugin (`copilot plugin marketplace update arkana` + `copilot plugin update <plugin>` y `/restart`).")
    return ""


def compose(home, force=False):
    """(ws, texto): el BRIEF de este workspace (o None) con, delante, el aviso de layout si procede."""
    ws = manifest.load(home)
    st = locate.state_dir(home)
    aliases = ws.aliases()
    text = brief(git_pending(ws, aliases), messaging_pending(st, aliases), active_plan(st), todo_pending(st), note_pending(st), force=force)
    aviso = layout_notice(home)
    if aviso:
        text = aviso + ("\n\n" + text if text else "\n")
    return ws, text
