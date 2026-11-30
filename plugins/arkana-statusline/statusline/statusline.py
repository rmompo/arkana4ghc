#!/usr/bin/env python3
"""Statusline de Arkana (dos líneas). Lee el JSON de Copilot CLI por stdin y escribe las líneas a stdout. Solo biblioteca estándar.

Cada componente se muestra como `ALIAS@rama:indicadores` (ARKANA, en la línea 1, muestra el directorio de trabajo en lugar de la rama), sin fondos de relleno: el alias en naranja (brillante el del directorio actual), la `@` y los `:` en rojo, el nombre de la
rama en gris (gris brillante la del componente actual) e indicadores en inverso, pegados y sin espacios (`◌353●6⇣?`), cada uno con texto negro sobre el color de su estado: ◌ sin seguimiento (rojo), ✚ preparados,
● modificados, ⇡ commits sin subir y ⇣ por bajar (amarillo) y ✓ si el local está limpio (verde); todo git local salvo ⇣ y solo los distintos de cero. ⇣ es lo único que depende
del remoto: el número si el último fetch de ese componente fue hace menos de 30 min, `⇣?` en su mismo hueco si no se sabe; sin rama remota no hay ⇡ ni ⇣.
Línea 1: la marca `Ø` (amarillo brillante, siempre), ARKANA, ` | ` (la barra en azul oscuro), `[■]` en inverso (texto negro sobre el color de su estado; gris en reposo) seguido de `sin plan activo` (con plan activo `[▶] 002/007 worker@plan:tarea descripción`), otra barra y, separados por un espacio, `P0.00 S0.00`
(texto rojo oscuro, sin fondo; créditos de IA: P plan, S sesión; `–` si no hay dato), `claude-sonnet-5.5 m` (texto magenta, sin fondo; Copilot manda el modelo como `claude-sonnet-5.5 · medium` y el esfuerzo se resume en `l m h H M` = low, medium,
high, xhigh, max) y `C61` (uso del contexto, sin fondo; el color del texto según el tramo: 0–40 verde, 41–75 amarillo, 76–100 rojo brillante). Copilot no manda `rate_limits`, coste en USD ni `project_dir`: esos segmentos no existen. Línea 2: los demás componentes, separados por un espacio.

Ancho estrecho (`fit_line1`, función pura, solo sobre los componentes de la línea 2): se acortan con `…` las ramas de los que no son el actual; luego sus alias; luego pasan
a más líneas. Nunca se recortan los contadores, ARKANA, el componente actual ni el plan, el coste, el modelo y el uso (en la línea 1 solo cede la descripción del plan).

Es la ÚNICA escritora de `.arkana/arkana-statusline/state/sessions/<sid>.json` (`{"session_id","cost_credits","ts"}`): el coste real de la sesión en créditos de IA (`ai_used.total_nano_aiu / 1e9`), que
solo recibe la statusline; sin dato (o a 0) no se escribe nada y quien lo lea lo toma como `null`; los hooks de arkana-agentic lo leen para el libro de sesiones. Solo se reescribe si cambia.
"""
import concurrent.futures
import datetime
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "..", "scripts", "_core")):          # copia instalada (arkana_core al lado) o árbol del plugin
    if os.path.isdir(os.path.join(_p, "arkana_core")):
        sys.path.insert(0, _p)

RESET = "\033[0m"
GRAY = "\033[90m"
ALIAS_CUR = "\033[1;38;5;214m"                                                # alias actual: texto naranja brillante, sin fondo
ALIAS_OTHER = "\033[38;5;208m"                                                 # resto de alias: texto naranja, sin fondo
BRANCH_CUR, BRANCH_OTHER = "\033[37m", "\033[90m"                              # rama: gris brillante (la del componente actual) y gris normal
RED, GREEN = "\033[31m", "\033[32m"
B_RED, B_GREEN, B_YELLOW, B_BLUE, B_CYAN = "\033[91m", "\033[92m", "\033[93m", "\033[94m", "\033[96m"
IND_BG = {B_RED: "\033[30;41m", B_YELLOW: "\033[30;43m", B_GREEN: "\033[30;42m", B_CYAN: "\033[30;46m"}   # indicadores en inverso: texto negro sobre el color de su estado
STATE_BG = {GRAY: "\033[30;100m", B_GREEN: "\033[30;102m", B_RED: "\033[30;101m", B_CYAN: "\033[30;106m", B_YELLOW: "\033[30;103m"}   # estado del plan `[■]` en inverso: texto negro sobre el color del símbolo
EVOLVE_MARK = " REQUIRED /arkana-evolve:apply "                                   # marca a la derecha de la línea 1 cuando el repo necesita migraciones
EVOLVE_STYLE = "\033[7;91m"                                                   # rojo brillante en inverso
EFFORT_GLYPH = {"low": "l", "medium": "m", "high": "h", "xhigh": "H", "max": "M"}        # nivel de esfuerzo del modelo: una letra (H mayúscula = xhigh, M mayúscula = max)
LOGO = "Ø"                                                                # marca de Arkana al inicio de la línea 1
MAGENTA = "\033[35m"                                                          # modelo: texto magenta, sin fondo
DARK_BLUE = "\033[34m"                                                        # separador ·: azul oscuro
FRESH_SECONDS = 30 * 60
RESERVED = 5                      # margen a la derecha que se deja libre (la barra de Copilot puede reservar columnas; 1 de holgura)
ANSI = re.compile(r"\033\[[0-9;]*m")


def plain(s):
    return ANSI.sub("", s)


def c(color, text):
    return f"{color}{text}{RESET}"


def trunc(text, n):
    return text if len(text) <= n else text[:max(n - 1, 1)] + "…"


def money(x):
    return f"{float(x):.2f}"


# ---------- git local ----------
def fetch_age(path):
    g = os.path.join(path, ".git")
    try:
        if os.path.isfile(g):                                            # worktree o submódulo: «gitdir: <ruta>»
            with open(g, encoding="utf-8") as f:
                d = f.read().strip().split(":", 1)[1].strip()
            g = d if os.path.isabs(d) else os.path.join(path, d)
        return time.time() - os.stat(os.path.join(g, "FETCH_HEAD")).st_mtime
    except (OSError, IndexError):
        return None


def ref_commit(path, ref):
    """Commit al que apunta `ref` (tag, rama o sha; también `origin/<ref>`), o None. Copia de `gitstate.ref_commit` de arkana-workspace."""
    for cand in (ref, "origin/" + ref):
        try:
            p = subprocess.run(["git", "--no-optional-locks", "-C", path, "rev-parse", "--verify", "--quiet", cand + "^{commit}"], capture_output=True, text=True,
                               timeout=4, env=dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C"), stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            return None
        if p.returncode == 0 and p.stdout.strip():
            return p.stdout.strip()
    return None


def git_state(path, watch=True, ref=None):
    """dict (branch, untracked, staged, modified, ahead, behind|None, has_remote) o None si no es un repo. Solo git local, sin red.
    Con `watch=False` no cuentan los cambios del árbol de trabajo (◌ ✚ ●) ni ⇣; sí ⇡ (copia de `gitstate.state` de arkana-workspace: un test comprueba que coinciden)."""
    try:
        p = subprocess.run(["git", "--no-optional-locks", "-C", path, "status", "--porcelain=v2", "--branch", "-uall"], capture_output=True, text=True,
                           timeout=4, env=dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C"), stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    s = {"branch": "", "untracked": 0, "staged": 0, "modified": 0, "ahead": 0, "behind": None, "has_remote": False}
    upstream = False
    for l in p.stdout.splitlines():
        if l.startswith("# branch.head "):
            s["branch"] = l.split(" ", 2)[2]
        elif l.startswith("# branch.upstream "):
            upstream = True
        elif l.startswith("# branch.ab "):
            a, b = l.split()[2:4]
            s["ahead"], behind = int(a[1:]), int(b[1:])
            age = fetch_age(path)
            s["behind"] = behind if age is not None and age < FRESH_SECONDS else None
        elif l.startswith("? "):
            s["untracked"] += 1
        elif l[:2] in ("1 ", "2 "):
            xy = l.split()[1]
            s["staged"] += xy[0] != "."
            s["modified"] += xy[1] != "."
        elif l.startswith("u "):
            s["modified"] += 1
    s["has_remote"] = upstream
    if not upstream:
        s["ahead"] = 0
    if not watch:
        s["untracked"] = s["staged"] = s["modified"] = 0
        s["behind"] = 0
    s["ref"], s["ref_ok"] = ref or "", None
    if ref:                                                              # componente de referencia: HEAD debe estar en su ref (también con watch=False)
        want = ref_commit(path, ref)
        try:
            head = subprocess.run(["git", "--no-optional-locks", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=4,
                                  env=dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C"), stdin=subprocess.DEVNULL).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            head = ""
        s["ref_ok"] = None if want is None else want == head
        if s["ref_ok"] and s["branch"] == "(detached)":
            s["branch"] = ref
    return s


# ---------- línea 1 (funciones puras) ----------
def branch_parts(s, branch_max=None):
    """[(símbolo, cantidad, color|None)] de la rama y sus indicadores. Solo la cantidad lleva color (el símbolo conserva el del bloque); ✓ va entero en verde."""
    br = s["branch"] or "?"
    parts = [(trunc(br, branch_max) if branch_max else br, "", None)]
    for sym, key, col in (("◌", "untracked", B_RED), ("✚", "staged", B_YELLOW), ("●", "modified", B_YELLOW), ("⇡", "ahead", B_YELLOW)):
        if s[key]:
            parts.append((sym, str(s[key]), col))
    if not (s["untracked"] or s["staged"] or s["modified"] or s["ahead"] or s.get("ref_ok") is False):
        parts.append(("", "✓", B_GREEN))
    if s["has_remote"]:
        if s["behind"] is None:
            parts.append(("⇣", "?", B_CYAN))
        elif s["behind"]:
            parts.append(("⇣", str(s["behind"]), B_YELLOW))
    if s.get("ref_ok") is False:
        parts.append(("≠", "ref", B_YELLOW))                             # HEAD se ha movido de la versión fijada
    return parts


def branch_label(s, branch_max=None):
    """` develop ◌13 ✚113 ●84 ⇡2 ⇣3 ` sin los espacios de los extremos. Los contadores nunca se recortan."""
    return " ".join(p + q for p, q, _ in branch_parts(s, branch_max))


def shorten_path(path, maxlen):
    """Acorta una ruta a `maxlen` columnas sustituyendo niveles por `…` del más alto al más bajo (el último nunca): `~/a/b/c/proj` → `~/…/b/c/proj` → `~/…/…/c/proj` → `~/…/…/…/proj`.
    Si ni así cabe, los niveles ocultos se juntan en `… …`: `~/… …/proj` (puede seguir sin caber)."""
    if len(path) <= maxlen:
        return path
    prefix, rest = ("~", path[1:]) if path.startswith("~") else ("", path)
    parts = [x for x in rest.split("/") if x]
    n = len(parts)
    if n < 2:
        return path
    for k in range(1, n):
        cand = prefix + "".join("/…" if i < k else "/" + parts[i] for i in range(n))
        if len(cand) <= maxlen:
            return cand
    return prefix + "/… …/" + parts[-1]


def entry(item, branch_max=None, alias_max=None, branch_text=None):
    """(texto plano, texto con ANSI) de un componente: `ALIAS@rama:indicadores`. @ y : rojos, rama en gris (más claro la del actual) e indicadores en inverso.
    `branch_text` sustituye a la rama (lo usa la línea 1 para mostrar el directorio de trabajo)."""
    alias = item["alias"] if not alias_max or item["current"] else trunc(item["alias"], alias_max)
    a_ansi = f"{ALIAS_CUR if item['current'] else ALIAS_OTHER}{alias}{RESET}"
    s = item["state"]
    if s is None:
        return alias + " —", a_ansi + " " + c(GRAY, "—")
    parts = branch_parts(s, None if item["current"] else branch_max)
    branch, ind = (branch_text if branch_text is not None else parts[0][0]), parts[1:]
    base = BRANCH_CUR if item["current"] else BRANCH_OTHER
    head = f"{a_ansi}{c(RED, '@')}{base}{branch}{RESET}"
    if not ind:
        return f"{alias}@{branch}", head
    plain_ind = "".join(p + q for p, q, _ in ind)                                # sin espacios: cada indicador ya es un bloque de color
    ansi_ind = "".join(f"{IND_BG[col]}{p}{q}{RESET}" for p, q, col in ind)
    return f"{alias}@{branch}:{plain_ind}", f"{head}{c(RED, ':')}{ansi_ind}"


SEP_PLAIN, SEP_ANSI = " ", " "                                            # separador entre los componentes de la línea 2: un espacio
BAR_PLAIN, BAR_ANSI = " | ", f" {DARK_BLUE}|{RESET} "                       # separador de la línea 1 (tras ARKANA y tras el plan): | en azul oscuro
LEVELS = [(None, None), (8, None), (5, None), (5, 4), (3, 3)]            # (máx. rama, máx. alias) de los componentes NO actuales


def fit_line1(items, usable):
    """Líneas (con ANSI) que contienen los componentes sin pasar de `usable` columnas: acorta ramas, luego alias y, por último, reparte en más líneas."""
    def build(level):
        bm, am = level
        return [entry(it, bm, am) for it in items]

    def width(es):
        return sum(len(p) for p, _ in es) + len(SEP_PLAIN) * max(len(es) - 1, 0)

    for level in LEVELS:
        es = build(level)
        if width(es) <= usable:
            return [SEP_ANSI.join(a for _, a in es)]
    lines, cur = [], []
    for e in build(LEVELS[-1]):                                          # empaqueta por orden: ARKANA primero, nada se recorta
        if cur and width(cur + [e]) > usable:
            lines.append(cur)
            cur = []
        cur.append(e)
    if cur:
        lines.append(cur)
    return [SEP_ANSI.join(a for _, a in ln) for ln in lines]


# ---------- línea 2 ----------
def pct_block(label, value):
    """`C35` sin fondo: color del texto según el tramo (0–40 verde, 41–75 amarillo, 76–100 rojo brillante)."""
    v = round(float(value))
    fg = 32 if v <= 40 else 33 if v <= 75 else 91
    return f"\033[{fg}m{label}{v}{RESET}", f"{label}{v}"


def plan_view(linea, sid, now, pid_alive):
    """Estado del plan para la línea 2 a partir de linea.json (lo reescribe el motor en cada transición; aquí no se calcula nada)."""
    estado = (linea or {}).get("estado") or ""
    ts = (linea or {}).get("ts")
    age = 0
    if ts:
        try:
            age = int((now - datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc).timestamp()) / 60)
        except ValueError:
            age = 0
    if estado in ("completado", "detenido", "fallido") and age > 30:
        estado = ""
    if sid and (linea or {}).get("session_id") != sid:
        estado = ""                                                      # el plan es de otra sesión de Copilot: en esta no hay plan
    v = {"sym": "■", "color": GRAY, "desc": "sin plan activo", "cuenta": "", "omit": 0, "ident": None, "gasto": 0.0}   # gasto en créditos; None = sin dato
    if not estado or not linea.get("plan"):
        return v
    t = linea.get("tareas") or {}
    plan, tarea, repo, pid = linea["plan"], linea.get("tarea"), linea.get("repo"), linea.get("worker_pid")
    v["ident"] = (repo, plan, tarea) if tarea and repo else (None, plan, None)
    if t.get("total"):
        v["cuenta"] = "%03d/%03d" % (int(t.get("actual") or t.get("hechas") or 0), int(t["total"]))
        v["omit"] = int(t.get("omitidas") or 0)
    g = linea.get("gasto_credits")
    v["gasto"] = float(g) if isinstance(g, (int, float)) and not isinstance(g, bool) else None
    asunto, gate = linea.get("asunto_corto") or "", linea.get("gate")
    if estado == "en_ejecucion":
        if pid and not pid_alive(int(pid)):
            v.update(sym="✗", color=B_RED, desc="worker interrumpido: ejecuta /arkana-agentic:fix")
        elif not pid and age >= 10:
            v.update(sym="✗", color=B_RED, desc=f"sin actividad desde hace {age} min")
        elif not pid:
            v.update(sym="▶", color=B_GREEN, desc="el orquestador decide el siguiente paso")
        else:
            v.update(sym="▶", color=B_GREEN, desc=asunto or "tarea en curso")
    elif estado == "esperando_usuario":
        v.update(sym="?", color=B_CYAN, desc=(asunto + " " if asunto else "") + "(esperando tu respuesta" + (f": {gate}" if gate else "") + ")")
    elif estado == "pausado":
        v.update(sym="‖", color=B_YELLOW, desc="pausado")
    elif estado == "completado":
        v.update(sym="✓", color=B_GREEN, desc="plan completado")
    elif estado == "detenido":
        v.update(sym="■", color=B_RED, desc="plan detenido")
    elif estado == "fallido":
        v.update(sym="✗", color=B_RED, desc="plan fallido")
    return v


def split_model(display):
    """`claude-sonnet-5.5 · medium` → (`claude-sonnet-5.5`, `medium`); sin sufijo de esfuerzo, (nombre, None)."""
    name, sep, eff = (display or "").partition(" · ")
    return (name.strip(), eff.strip() or None) if sep else ((display or "").strip(), None)


def line2(plan, session_cost, model, effort, usage, usable):
    """Plan, ` | ` y, separados por un espacio, `P0.00 S0.00` (rojo oscuro, créditos), modelo (magenta) y `C35`. Solo se recorta la descripción del plan."""
    cost = f"P{money(plan['gasto']) if plan['gasto'] is not None else '–'} S{money(session_cost) if session_cost is not None else '–'}"
    glyph = EFFORT_GLYPH.get(str(effort).lower()) if effort else None
    model_txt = f"{model}" + ((" " + glyph) if glyph else (f" ({effort})" if effort else "")) if model else ""   # un nivel desconocido se muestra en texto
    blocks = [pct_block(l, v) for l, v in usage if v is not None]

    def compose(desc):
        pa = [f"{STATE_BG[plan['color']]}[{plan['sym']}]{RESET}"]                  # el estado va en inverso, con el color de fondo de su símbolo
        pp = [f"[{plan['sym']}]"]
        if plan["cuenta"]:
            pa.append(c(GRAY, plan["cuenta"])); pp.append(plan["cuenta"])
        if plan["omit"]:
            pa.append(c(GRAY, "(") + c(RED, "✗") + c(GRAY, f"{plan['omit']})")); pp.append(f"(✗{plan['omit']})")
        if plan["ident"]:
            repo, pl, tarea = plan["ident"]
            if repo:
                pa.append(c(B_YELLOW, repo) + c(B_RED, "@") + c(B_BLUE, pl) + c(B_RED, ":") + c(B_BLUE, tarea)); pp.append(f"{repo}@{pl}:{tarea}")
            else:
                pa.append(c(B_BLUE, pl)); pp.append(pl)
        if desc:
            pa.append(c(GRAY, desc)); pp.append(desc)
        segs = [(" ".join(pa), " ".join(pp)), (c(RED, cost), cost)]
        if model_txt:
            segs.append((c(MAGENTA, model_txt), model_txt))
        if blocks:
            segs.append((" ".join(a for a, _ in blocks), " ".join(p for _, p in blocks)))
        return BAR_ANSI.join([segs[0][0], " ".join(a for a, _ in segs[1:])]), len(BAR_PLAIN.join([segs[0][1], " ".join(p for _, p in segs[1:])]))

    desc = plan["desc"]
    out, n = compose(desc)
    if n > usable and desc:
        avail = usable - (n - len(desc))
        desc = trunc(desc, avail) if avail >= 6 else ""
        out, n = compose(desc)
    return out


def render(data, width):
    """Todas las líneas de la statusline como lista de cadenas con ANSI (función pura: no lee nada)."""
    usable = width - RESERVED
    head, rest = data["items"][:1], data["items"][1:]

    def linea1(room):
        first = ""
        if head:                                                         # ARKANA (o la única pieza) va entera delante del plan, el coste, el modelo y el uso
            cwd = data.get("cwd")                                        # con workspace: ARKANA@{directorio de trabajo}, acortado con … si no cabe (la descripción del plan cede antes)
            btxt = None
            if cwd:
                base, _ = entry(head[0], branch_text="")
                minimo = len(ANSI.sub("", line2(data["plan"], data["session_cost"], data["model"], data["effort"], data["usage"], 0)))
                btxt = shorten_path(cwd, room - len(LOGO) - len(base) - len(BAR_PLAIN) - minimo)
            plain, ansi = entry(head[0], branch_text=btxt)
            first = c(B_YELLOW, LOGO) + ansi + BAR_ANSI                  # Ø (amarillo brillante, siempre) delante de ARKANA
            room = room - len(LOGO) - len(plain) - len(BAR_PLAIN)
        return first + line2(data["plan"], data["session_cost"], data["model"], data["effort"], data["usage"], room)

    line1, alone = linea1(usable), None
    if data.get("evolve"):                                               # «REQUIRED /arkana-evolve:apply» en rojo brillante inverso, todo a la derecha de la primera línea
        apretada = linea1(usable - len(EVOLVE_MARK) - 1)                 # primero cede la descripción del plan para hacerle sitio
        libre = usable - len(ANSI.sub("", apretada)) - len(EVOLVE_MARK)
        if libre >= 1:
            line1 = apretada + " " * libre + c(EVOLVE_STYLE, EVOLVE_MARK)
        else:                                                            # lo que nunca se recorta ya llena la línea: la marca va sola, a la derecha, justo debajo (no se corta ni recorta nada)
            alone = " " * max(usable - len(EVOLVE_MARK), 0) + c(EVOLVE_STYLE, EVOLVE_MARK)
    lines = [line1] + ([alone] if alone else [])
    if rest:                                                             # el resto de componentes, en la línea siguiente (más si no caben)
        lines += fit_line1(rest, usable)
    if data.get("aviso"):
        lines.append(c(B_YELLOW, "⚠ " + data["aviso"]))
    return lines


# ---------- entrada/salida ----------
def term_width():
    if os.environ.get("COLUMNS", "").isdigit():
        return int(os.environ["COLUMNS"])
    for fd in (2, 1, 0):
        try:
            return os.get_terminal_size(fd).columns
        except OSError:
            pass
    try:
        with open("/dev/tty") as f:
            return os.get_terminal_size(f.fileno()).columns
    except OSError:
        return 120


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_session_cost(home, sid, cost):
    """ÚNICA escritora del coste real de la sesión. Solo si cambia; modo 600 en carpeta 700."""
    if not sid or not re.fullmatch(r"[A-Za-z0-9_-]+", sid) or not cost or cost <= 0:
        return
    base = os.environ.get("ARKANA_STATUSLINE_DIR") or os.path.join(home, ".arkana", "arkana-statusline")
    d = os.path.join(base, "state", "sessions")
    f = os.path.join(d, sid + ".json")
    prev = read_json(f)
    if isinstance(prev, dict) and prev.get("cost_credits") == cost:
        return
    try:
        os.makedirs(d, mode=0o700, exist_ok=True)
        tmp = f + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"session_id": sid, "cost_credits": cost, "ts": int(time.time())}, fh)
        os.replace(tmp, f)
    except OSError:
        pass


def collect(inp):
    """Lee el entorno (workspace, git, plan) y devuelve los datos de render."""
    cwd = (inp.get("workspace") or {}).get("current_dir") or inp.get("cwd") or os.getcwd()
    home = ws = None
    aviso = None
    try:
        from arkana_core import locate, manifest
        home = locate.find_home(cwd)
        ws = manifest.load(home) if home else None
    except Exception as e:                                               # sin manifiesto legible no hay componentes: se dice, no se pierde la línea en silencio
        aviso = "workspace no cargado: " + " ".join(str(e).split())[:110] + " (¿copia de la statusline desactualizada? /arkana-statusline:fix)"
        home = ws = None
    if ws is not None:
        cur = ws.owner_of(cwd)
        flags = {a: ws.flags(a) for a in ws.aliases()}
        aliases = ["arkana"] + [a for a in ws.aliases(False) if flags[a]["statusline"] or a == cur]       # un componente oculto se ve mientras estás dentro: la barra siempre te ubica
        paths = {a: ws.path(a) for a in aliases}
        names = {a: manifest.display(a) for a in aliases}
    else:
        base = os.path.basename(cwd.rstrip("/")) or "~"
        aliases, paths, names, cur = [base], {base: cwd}, {base: base}, base
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        states = dict(zip(aliases, ex.map(lambda a: git_state(paths[a], flags[a]["watch"] if ws is not None else True, (flags[a]["ref"] or None) if ws is not None and flags[a]["mode"] == "reference" else None) if os.path.isdir(paths[a]) else None, aliases)))
    items = [{"alias": names[a], "current": a == cur, "state": states[a]} for a in aliases]
    sid = inp.get("session_id")
    linea = None
    if home:
        ad = os.environ.get("ARKANA_AGENTIC_DIR") or os.path.join(home, ".arkana", "arkana-agentic")
        linea = read_json(os.path.join(ad, "state", "run", "linea.json")) or read_json(os.path.join(ad, "run", "linea.json"))
    nano = (inp.get("ai_used") or {}).get("total_nano_aiu")
    cost = round(nano / 1e9, 6) if isinstance(nano, (int, float)) and not isinstance(nano, bool) else None        # créditos de IA de la sesión; sin dato → None
    if home:
        write_session_cost(home, sid, cost)
    shown = None
    if home:                                                             # directorio de trabajo con el home como ~ (lo muestra ARKANA en la línea 1)
        shown = cwd
        h = os.path.expanduser("~")
        if h and h != "/" and (cwd == h or cwd.startswith(h.rstrip("/") + "/")):
            shown = "~" + cwd[len(h.rstrip("/")):]
    evolve = False
    if home:                                                             # el repo está en un layout anterior al que conoce esta versión: faltan migraciones (/arkana-evolve:apply)
        try:
            from arkana_core import project
            evolve = project.layout(home) < project.LAYOUT_KNOWN
        except Exception:
            evolve = False
    cw = inp.get("context_window") or {}
    model, effort = split_model((inp.get("model") or {}).get("display_name"))
    return {"aviso": aviso, "evolve": evolve, "cwd": shown, "items": items, "plan": plan_view(linea, sid, time.time(), pid_alive), "session_cost": cost,
            "model": model, "effort": effort,
            "usage": [("C", cw.get("used_percentage"))]}


def main():
    try:
        inp = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        inp = {}
    try:
        print("\n".join(render(collect(inp), term_width())))
    except Exception as e:                                               # una statusline nunca debe romper la sesión
        print(f"arkana-statusline: {type(e).__name__}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
