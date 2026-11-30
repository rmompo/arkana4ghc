#!/usr/bin/env python3
"""Libro de planes y sesiones de arkana-agentic: solo METADATOS (nunca contenido de conversaciones ni de ficheros).

  data/ledger/plans/<plan>.json      id, fechas, estado, componentes, ramas e integración, gasto total y por tarea/intento
  data/ledger/sessions/<sid>.json    id, inicio/fin, componente, plan, duración, tokens, coste y de dónde sale (`cost_source`)

El **coste real de una sesión lo escribe la statusline** (es lo único que lo recibe): `.arkana/arkana-statusline/state/sessions/<sid>.json`
(`{"session_id","cost_credits","ts"}`; su única escritora).
Los hooks solo LEEN ese fichero. Los tokens (y los créditos, si la statusline no los tiene) salen del `session.shutdown` de `session-state/<sid>/events.jsonl`
de Copilot y la duración, de los hooks. Sin ninguno de los dos el coste queda vacío (`null`): no se estima nunca.

Retención: pasados `ledger_retention_days` (política; 90 por defecto) se conservan los apuntes (totales) y se purga el detalle (desglose por tarea,
intento y tipo de token), y se marca `detalle_purgado`.

Uso (hooks):  ledger.py hook session-start|session-end   (JSON del evento por stdin; no hace nada en un worker ni fuera de un workspace)
"""
import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "_core"))
import paths  # noqa: E402
import state  # noqa: E402
from arkana_core import datafiles, locate, manifest  # noqa: E402

SCHEMA = 1


def _sid(sid):
    return "".join(c for c in str(sid or "") if c.isalnum() or c in "-_")[:80]


def plans_dir():
    return os.path.join(state.ledger_dir(), "plans")


def sessions_dir():
    return os.path.join(state.ledger_dir(), "sessions")


# ---------- coste y tokens ----------
def statusline_cost(sid):
    """(coste, ts) leído de lo que escribe la statusline, o (None, None). Nunca estima."""
    sid = _sid(sid)
    if not sid:
        return None, None
    new = datafiles.read_json(os.path.join(paths.plugins_dir(), "arkana-statusline", "state", "sessions", sid + ".json"))
    if isinstance(new, dict) and isinstance(new.get("cost_credits"), (int, float)):
        return float(new["cost_credits"]), new.get("ts")
    return None, None


def copilot_home():
    return os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot")


def session_usage(sid):
    """(tokens, creditos) del evento `session.shutdown` de `<COPILOT_HOME>/session-state/<sid>/events.jsonl`, o (None, None). Es la contabilidad que Copilot
    escribe al cerrar la sesion; el hook sessionEnd puede ejecutarse antes de que exista, y entonces no hay dato (nunca se estima)."""
    sid = _sid(sid)
    if not sid:
        return None, None
    snap = None
    try:
        with open(os.path.join(copilot_home(), "session-state", sid, "events.jsonl"), encoding="utf-8", errors="replace") as f:
            for l in f:
                if '"session.shutdown"' not in l:
                    continue
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                if d.get("type") == "session.shutdown":
                    snap = (d.get("data") or {}).get("accountingSnapshot")
    except OSError:
        return None, None
    if not isinstance(snap, dict):
        return None, None
    td = snap.get("tokenDetails") or {}
    tok = {k: int(((td.get(src) or {}).get("tokenCount")) or 0) for k, src in (("input", "input"), ("output", "output"), ("cache_write", "cache_write"), ("cache_read", "cache_read"))}
    nano = snap.get("totalNanoAiu")
    return tok, (float(nano) / 1e9 if isinstance(nano, (int, float)) else None)


# ---------- planes ----------
def plan_record(pid, plan_dir=None):
    d = plan_dir or state.plan_dir(pid)
    plan = state.load_json(os.path.join(d, "plan.json"))
    tareas = []
    td = os.path.join(d, "tareas")
    for f in sorted(os.listdir(td)) if os.path.isdir(td) else []:
        try:
            t = state.load_json(os.path.join(td, f))
        except (OSError, ValueError):
            continue
        intentos, gasto = [], 0.0
        for n in range(1, int(t.get("intentos") or 0) + 1):
            try:
                raw = state.load_json(os.path.join(d, "informes", f"{t['id']}.{n}.raw.json"))
            except (OSError, ValueError):
                continue
            c = float(((raw.get("resultado") or {}).get("creditos")) or 0)
            gasto += c
            intentos.append({"intento": n, "gasto_credits": round(c, 4), "duracion_s": raw.get("duracion_s")})
        tareas.append({"id": t["id"], "repo": t.get("repo"), "estado": t.get("estado"), "gasto_credits": round(gasto, 4), "intentos": intentos})
    hist = plan.get("historial") or []
    terminado = hist[-1].get("fecha") if hist and plan.get("estado") in state.TERMINAL_PLAN_STATES else None
    return {"schema_version": SCHEMA, "id": plan.get("id", pid), "asunto": plan.get("asunto", ""), "estado": plan.get("estado"),
            "creado": plan.get("creado"), "aprobado": plan.get("aprobado"), "terminado": terminado,
            "componentes": sorted({t["repo"] for t in tareas if t.get("repo")}),
            "ramas": {k: {x: v.get(x) for x in ("nombre", "original", "decision", "integrado_hasta") if v.get(x)} for k, v in (plan.get("ramas") or {}).items()},
            "gasto_credits": round(float((plan.get("contadores") or {}).get("gasto_credits", 0)), 4), "tareas": tareas}


def snapshot_plan(pid, plan_dir=None):
    rec = plan_record(pid, plan_dir)
    os.makedirs(plans_dir(), exist_ok=True)
    datafiles.atomic_write_json(os.path.join(plans_dir(), rec["id"] + ".json"), rec)
    return rec


def all_plans():
    """Registros de todos los planes: los vivos (leídos ahora de state/planes), los archivados y, si ya no existen, el apunte del libro."""
    res = {}
    for pid in sorted(os.listdir(plans_dir())) if os.path.isdir(plans_dir()) else []:
        r = datafiles.read_json(os.path.join(plans_dir(), pid))
        if isinstance(r, dict) and r.get("id"):
            res[r["id"]] = r
    for base in (state.planes_dir(), state.archive_dir()):
        for pid in sorted(os.listdir(base)) if os.path.isdir(base) else []:
            try:
                if not (res.get(pid) or {}).get("detalle_purgado"):
                    res[pid] = plan_record(pid, os.path.join(base, pid))
            except (OSError, ValueError, KeyError):
                continue
    return res


# ---------- sesiones ----------
def session_file(sid):
    return os.path.join(sessions_dir(), _sid(sid) + ".json")


def all_sessions():
    res = {}
    for f in sorted(os.listdir(sessions_dir())) if os.path.isdir(sessions_dir()) else []:
        r = datafiles.read_json(os.path.join(sessions_dir(), f))
        if isinstance(r, dict) and r.get("session_id"):
            if r.get("ended") is None or r.get("cost_credits") is None:             # sesión abierta o sin coste todavía: se refresca con lo último de la statusline
                c, _ = statusline_cost(r["session_id"])
                if c is not None:
                    r = dict(r, cost_credits=round(c, 4), cost_source="statusline")
            res[r["session_id"]] = r
    # sesiones que la statusline vio pero que aun no tienen apunte en el libro (anteriores a los hooks, o sin SessionEnd): solo coste y fecha
    seen = {}
    base = os.path.join(paths.plugins_dir(), "arkana-statusline", "state", "sessions")
    for f in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        sid = f[:-5] if f.endswith(".json") else f
        if sid in res or sid in seen or _sid(sid) != sid:
            continue
        c, ts = statusline_cost(sid)
        if c is not None:
            when = datetime.datetime.fromtimestamp(float(ts), datetime.timezone.utc) if isinstance(ts, (int, float)) else None
            seen[sid] = {"schema_version": SCHEMA, "session_id": sid, "started": _iso(when) if when else None, "ended": None, "component": None, "plan": None,
                         "cost_credits": round(c, 4), "cost_source": "statusline", "sin_apunte": True}
    res.update(seen)
    return res


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(dt=None):
    return (dt or _now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(ts):
    try:
        return datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except (TypeError, ValueError):
        return None


def active_plan_of(sid):
    """Plan que gobierna esta sesión (linea.json guarda el session_id), o None."""
    try:
        l = state.load_json(os.path.join(state.run_dir(), "linea.json"))
    except (OSError, ValueError):
        return None
    return l.get("plan") if l.get("session_id") == sid else None


def record_session(ev, phase):
    sid = _sid(ev.get("sessionId"))
    if not sid:
        return None
    f = session_file(sid)
    cur = datafiles.read_json(f, {}) or {}
    cwd = ev.get("cwd") or os.getcwd()
    comp = cur.get("component")
    if not comp:
        try:
            comp = manifest.load(locate.find_home(cwd)).owner_of(cwd)
        except Exception:
            comp = None
    rec = dict({"schema_version": SCHEMA, "session_id": sid, "started": _iso(), "ended": None, "component": comp, "plan": None,
                "duration_s": None, "tokens": None, "cost_credits": None, "cost_source": None}, **cur)
    rec["component"] = rec.get("component") or comp
    plan = active_plan_of(sid)
    if plan:
        rec["plan"] = plan
        try:
            snapshot_plan(plan)
        except (OSError, ValueError, KeyError):
            pass
    if phase == "end":
        t0 = _parse(rec.get("started"))
        rec["ended"] = _iso()
        rec["duration_s"] = int((_now() - t0).total_seconds()) if t0 else None
        tok, cred = session_usage(sid)
        if tok is not None:
            rec["tokens"] = tok
        c, _ = statusline_cost(sid)
        if c is not None:
            rec["cost_credits"], rec["cost_source"] = round(c, 4), "statusline"
        elif cred is not None:
            rec["cost_credits"], rec["cost_source"] = round(cred, 4), "session-state"
        rec["end_reason"] = ev.get("reason")
    os.makedirs(sessions_dir(), exist_ok=True)
    datafiles.atomic_write_json(f, rec)
    return rec


# ---------- retención ----------
def purge(days=None, dry=False):
    """Conserva los apuntes y purga el detalle de lo anterior a `days`. -> {planes, sesiones} purgados."""
    days = days if days is not None else state.load_policy()["limites"].get("ledger_retention_days", 90)
    lim = _now() - datetime.timedelta(days=days)
    n = {"planes": 0, "sesiones": 0}
    for d, kind in ((plans_dir(), "planes"), (sessions_dir(), "sesiones")):
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p = os.path.join(d, f)
            r = datafiles.read_json(p)
            if not isinstance(r, dict) or r.get("detalle_purgado"):
                continue
            when = _parse(r.get("terminado") or r.get("creado") if kind == "planes" else r.get("ended") or r.get("started"))
            if when is None or when >= lim:
                continue
            n[kind] += 1
            if dry:
                continue
            if kind == "planes":
                r["tareas"] = [{"id": t["id"], "repo": t.get("repo"), "gasto_credits": t.get("gasto_credits")} for t in r.get("tareas", [])]
            elif r.get("tokens"):
                r["tokens"] = {"total": sum(r["tokens"].values())}
            r["detalle_purgado"] = True
            datafiles.atomic_write_json(p, r)
    return n


def purge_daily():
    """Una vez al día como mucho (marca en el propio libro); nunca falla."""
    mark = os.path.join(state.ledger_dir(), ".purga")
    try:
        if os.path.exists(mark) and time.time() - os.path.getmtime(mark) < 86400:
            return
        purge()
        os.makedirs(state.ledger_dir(), exist_ok=True)
        with open(mark, "w") as f:
            f.write(_iso())
    except Exception:
        pass


# ---------- hooks ----------
def hook_main(argv):
    if os.environ.get("ARKANA_WORKER") == "1" or len(argv) < 2:
        return 0
    try:
        ev = json.loads(sys.stdin.read() or "{}")
        home = locate.find_home(ev.get("cwd") or None)
        if not home:
            return 0
        os.environ.setdefault("ARKANA_HOME", home)
        record_session(ev, "end" if argv[1] == "session-end" else "start")
        if argv[1] == "session-end":
            purge_daily()
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "hook":
        sys.exit(hook_main(sys.argv[1:]))
