#!/usr/bin/env python3
"""Lanza UN worker (copilot -p sin shell) para una tarea y espera a que termine. Es el unico camino para ejecutar workers.

Uso:  launch-worker.sh <plan-id> <tarea-id>
Salida: lineas ESTADO|ID|detalle.  Codigos: 0 el worker corrio (el informe crudo queda guardado; falta 'finish'),
        1 error, 2 uso, 3 precondicion (worker vivo, plan sin aprobar o alterado, repo sucio...), 6 limite, 7 parada/pausa.

Variables: ARKANA_AGENTIC_COPILOT_BIN (por defecto 'copilot'; las pruebas usan un copilot falso), ARKANA_AGENTIC_OWNER_PID
(pid que debe seguir vivo; 'none' lo desactiva), ARKANA_AGENTIC_MODEL, ARKANA_AGENTIC_EFFORT (nivel de `--reasoning-effort`).

Contencion (D-05): el worker NO tiene shell (`--available-tools` solo de ficheros), corre con un COPILOT_HOME aislado y desechable (sin plugins, hooks, MCP
ni carpetas de confianza del usuario), con reglas `--allow-tool`/`--deny-tool` por ruta, sin instrucciones de repo (`--no-custom-instructions`) y sin el
temporal del sistema. Los limites de turnos y tiempo se aplican supervisando el JSONL; el coste (creditos) solo se conoce al terminar.
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inbox  # noqa: E402
import paths  # noqa: E402
import repos  # noqa: E402
import snapshot  # noqa: E402
import state  # noqa: E402
import stream  # noqa: E402

PLUGIN = state.PLUGIN
# Semilla de mensajería de un repo (el worker no la ve)
_signal_state = {"pgid": None, "recibida": False}


def fail_exit(codigo, msg):
    print(f"FAIL|launch|{msg}")
    return codigo


def pid_alive(pid, marcador=None):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            if f.read().rsplit(") ", 1)[-1].split()[0] == "Z":
                return False
        if marcador:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                return marcador in f.read().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        return False
    return True


def live_worker():
    try:
        w = state.load_json(os.path.join(state.run_dir(), "worker.json"))
    except (FileNotFoundError, ValueError):
        return None
    return w if pid_alive(w.get("pid", 0), w.get("marcador")) else None


def detect_owner():
    v = os.environ.get("ARKANA_AGENTIC_OWNER_PID")
    if v:
        return None if v == "none" else int(v)
    pid = os.getppid()
    for _ in range(12):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                argv0 = f.read().split(b"\0")[0].decode(errors="replace")
            if os.path.basename(argv0) == "copilot":                     # su `comm` puede salir como MainThread: se mira argv[0]
                return pid
            with open(f"/proc/{pid}/status", encoding="utf-8") as f:
                ppid = int(next(l for l in f if l.startswith("PPid:")).split()[1])
        except (OSError, StopIteration, ValueError):
            return None
        if ppid in (0, 1):
            return None
        pid = ppid
    return None


# Rutas del repo donde el worker NO puede escribir (patrones relativos al repo): ficheros de instrucciones, de configuracion de Copilot/Claude y de
# persistencia. Un worker que reescribiera `.github/hooks/` o `.mcp.json` ejecutaria codigo en la siguiente sesion.
PROTECTED_WRITE = (".git/**", ".husky/**", ".claude/**", ".copilot/**", ".agents/**", ".github/copilot-instructions.md", ".github/instructions/**",
                   ".github/hooks/**", ".github/agents/**", ".github/skills/**", ".github/copilot/**", ".github/mcp.json", ".mcp.json",
                   "ARKANA*", "CLAUDE.md", "**/CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "**/AGENTS.md", "GEMINI.md", "**/GEMINI.md", ".env*", "**/.env*")
# De las anteriores, las que el usuario puede autorizar para UNA tarea (ficheros de instrucciones, no codigo que se ejecute). El resto (.git, .husky,
# .claude, .env*, hooks...) nunca se levanta: un gate sobre ellas solo admite omitir o detener.
AUTHORIZABLE_DENIED = ("ARKANA.local.md", "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md")
HOME_DENY_READ = (".git-credentials", ".ia4d/**", ".claude/**", ".copilot/**", ".npmrc", ".config/gh/**", ".ssh/**", ".gnupg/**")
# Variables que hereda el worker (el resto del entorno no pasa): lo minimo para ejecutarse, el proxy, la autenticacion por token y las de prueba.
ENV_PASS = ("PATH", "LANG", "LC_ALL", "TERM", "TZ", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
            "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS", "COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")
ENV_PREFIJOS = ("ARKANA_", "FAKE_")


def tools_for(perfil):
    return ["view", "glob", "grep"] if perfil == "lectura" else ["view", "create", "edit", "glob", "grep"]


def escaping_links(repo, limite=100000):
    """Enlaces simbolicos del repo que apuntan fuera de el: el worker no debe usarlos para leer ni escribir fuera (las reglas de ruta son lexicas)."""
    raiz, res, vistos = os.path.realpath(repo), [], 0
    for dp, dns, fns in os.walk(repo):
        dns[:] = [d for d in dns if d not in (".git", "node_modules")]
        for n in dns + fns:
            p = os.path.join(dp, n)
            vistos += 1
            if vistos > limite:
                return res
            if os.path.islink(p):
                destino = os.path.realpath(p)
                if destino != raiz and not destino.startswith(raiz + os.sep):
                    res.append(p)
    return res


def worker_rules(repo, perfil, lectura_extra, home_aislado, authorized=()):
    """(allow, deny) de reglas read()/write() del worker, con rutas absolutas. Las reglas de ruta solo gobiernan las herramientas de ficheros: por eso el worker no tiene shell."""
    h = os.path.expanduser("~")
    meta = paths.plugins_dir()
    allow = [f"read({repo}/**)"] + [f"read({r}/**)" for r in lectura_extra]
    if perfil == "edicion":
        allow.append(f"write({repo}/**)")
    levantar = {p for rel in authorized if rel in AUTHORIZABLE_DENIED for p in (rel, "**/" + rel)}   # lo autorizado en un gate para esta tarea
    deny = [f"write({repo}/{p})" for p in PROTECTED_WRITE if p not in levantar]
    deny += [f"read({repo}/.env*)", f"read({repo}/**/.env*)"]
    deny += [f"read({h}/{p})" for p in HOME_DENY_READ]
    for base in (meta, home_aislado):                                    # metadatos de Arkana (con las credenciales) y el home aislado del propio worker
        deny += [f"read({base}/**)", f"write({base}/**)"]
    deny += [f"read({meta}/.credentials)", f"write({meta}/.credentials)"]   # explicitas: las credenciales no se tocan aunque cambie la regla general
    for r in lectura_extra:
        deny += [f"read({r}/.env*)", f"read({r}/**/.env*)", f"write({r}/**)"]
    for enlace in escaping_links(repo):
        deny += [f"{op}({base})" for base in (enlace, enlace + "/**") for op in ("read", "write")]
    return allow, deny


def prepare_home(destino, real=None):
    """COPILOT_HOME desechable del worker: solo la autenticacion del usuario (sin `trustedFolders`, para que ningun repo cargue hooks, skills ni MCP) y
    `disableAllHooks`. Sin config.json se sigue (puede haber autenticacion por token en el entorno). Devuelve None o un texto de error."""
    os.makedirs(destino, mode=0o700, exist_ok=True)
    real = real or os.environ.get("COPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".copilot")
    try:
        with open(os.path.join(real, "config.json"), encoding="utf-8") as f:
            texto = f.read()
    except FileNotFoundError:
        texto = None
    except OSError as e:
        return f"no se puede leer la autenticacion de Copilot: {e.strerror}"
    if texto is not None:
        try:
            cfg = json.loads("\n".join(l for l in texto.splitlines() if not l.lstrip().startswith("//")))
        except ValueError:
            return "el config.json de Copilot no se puede interpretar: no se arranca el worker (no se copia sin poder quitar las carpetas de confianza)"
        cfg.pop("trustedFolders", None)
        fd = os.open(os.path.join(destino, "config.json"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
    with open(os.path.join(destino, "settings.json"), "w", encoding="utf-8") as f:
        json.dump({"disableAllHooks": True}, f)
    return None


def worker_env(home_aislado):
    env = {k: v for k, v in os.environ.items() if k in ENV_PASS or k.startswith(ENV_PREFIJOS)}
    env.update(HOME=home_aislado, COPILOT_HOME=home_aislado, NO_COLOR="1", ARKANA_WORKER="1")
    return env


def bullet_list(items, vacio="(ninguno)"):
    return "\n".join(f"- {x}" for x in items) if items else vacio


def rules_text():
    """Reglas no negociables del worker. Copilot no tiene `--append-system-prompt-file`: van al inicio del prompt. El override es solo para pruebas (modo adversario)."""
    ruta = os.environ.get("ARKANA_AGENTIC_RULES_FILE") or os.path.join(PLUGIN, "templates", "worker-rules.md")
    try:
        with open(ruta, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def build_prompt(plan, tarea, intento, repo_ruta, efectivos, rama="", mensajes=(), esquema=""):
    ctx = tarea.get("contexto") or {}
    try:
        with open(os.path.join(repo_ruta, "ARKANA.local.md"), encoding="utf-8") as f:
            normas = f.read().strip()[:20000] or "(sin normas)"
    except FileNotFoundError:
        normas = "(el repo no tiene notas locales ARKANA.local.md; las normas del trabajo viajan en las instrucciones y el contexto de la tarea)"
    extractos = "\n\n".join(f"[{e['origen']}{(' ' + e['lineas']) if e.get('lineas') else ''}]\n{e['texto']}"
                            for e in ctx.get("extractos", [])) or "(ninguno)"
    criterios = [f"{c['id']}: {c['descripcion']}" + (f" (se verifica automaticamente: {c['verificacion']})" if c.get("verificacion") else "")
                 for c in tarea["criterios_aceptacion"]]
    valores = {
        "tarea_id": tarea["id"], "plan_id": plan["id"], "asunto": tarea["asunto"], "repo": tarea["repo"],
        "perfil": tarea["perfil"], "rama": rama, "intento": str(intento), "max_attempts": str(efectivos["max_attempts_per_task"]),
        "objetivo": tarea["objetivo"], "instrucciones": "\n".join(tarea["instrucciones"]), "criterios": bullet_list(criterios),
        "ficheros": bullet_list(ctx.get("ficheros", [])), "extractos": extractos,
        "rutas_permitidas": bullet_list(tarea.get("rutas_permitidas") or ["todo el repositorio (salvo rutas protegidas)"]),
        "mensajes": inbox.render(mensajes), "normas": normas, "feedback": bullet_list(tarea.get("feedback", []), "(primer intento)"), "esquema": esquema,
    }
    with open(os.path.join(PLUGIN, "templates", "worker-prompt.md.tpl"), encoding="utf-8") as f:
        tpl = f.read()
    cuerpo = re.sub(r"\{\{(\w+)\}\}", lambda m: valores.get(m.group(1), m.group(0)), tpl)
    reglas = rules_text()
    if tarea["perfil"] == "lectura":
        reglas += "\n\nPerfil de LECTURA: en esta tarea solo dispones de `view`, `glob` y `grep`; `create` y `edit` NO están disponibles."
    return reglas + "\n\n---\n\n" + cuerpo


def kill_group(pgid, senal=signal.SIGTERM):
    try:
        os.killpg(pgid, senal)
    except (ProcessLookupError, PermissionError):
        pass


def kill_worker(w, motivo, gracia=None):
    """Mata el grupo de procesos de un worker (SIGTERM, y SIGKILL tras la gracia) dejando constancia del motivo."""
    gracia = float(os.environ.get("ARKANA_AGENTIC_KILL_GRACE", "10")) if gracia is None else gracia
    state.save_json(os.path.join(state.run_dir(), "killed.json"),
                       {"pid": w["pid"], "pgid": w["pgid"], "motivo": motivo, "ts": state.now_iso()})
    kill_group(w["pgid"], signal.SIGTERM)
    fin = time.time() + gracia
    while time.time() < fin:
        try:
            os.killpg(w["pgid"], 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    kill_group(w["pgid"], signal.SIGKILL)


def cleanup_after_kill(w, motivo):
    """Si el lanzador ya no esta para hacerlo, deja la tarea y los ficheros de ejecucion en orden."""
    nuevo = "cancelada" if motivo == "stop_force" else "interrumpida"
    try:
        state.transition_task(w["plan"], w["tarea"], nuevo, "script", f"worker detenido: {motivo}")
    except (state.IllegalTransition, FileNotFoundError):
        pass
    for f in ("worker.json", "killed.json") + (("STOP-FORCE",) if motivo == "stop_force" else ()):
        try:
            os.unlink(os.path.join(state.run_dir(), f))
        except FileNotFoundError:
            pass


def _signal_handler(signum, _frame):
    _signal_state["recibida"] = True
    if _signal_state["pgid"]:
        kill_group(_signal_state["pgid"])


def prepare_branch(plan, tarea, repo_ruta):
    """Todo el trabajo de un plan en un repo va en UNA rama, arkana-worker/<plan>, que crea este script (el worker no tiene git) antes de lanzarlo.
    La primera tarea del repo la crea desde develop y guarda la rama original; las siguientes (y los reintentos) solo se colocan en ella."""
    rama = repos.plan_branch(plan["id"])
    rid = tarea["repo"]
    if repos.branch_exists(repo_ruta, rama):
        if repos.current_branch(repo_ruta) != rama:
            r = repos.git(repo_ruta, "switch", rama)
            if r.returncode:
                return None, f"no se pudo cambiar a {rama}: {r.stderr.strip()[:200]}"
        return rama, None
    if not repos.branch_exists(repo_ruta, "develop"):
        return None, "no existe la rama develop local desde la que crear la rama del plan"
    actual = repos.current_branch(repo_ruta) or "develop"
    original = "develop" if repos.is_plan_branch(actual) else actual          # no tomar como original la rama de otro plan
    r = repos.git(repo_ruta, "switch", "-c", rama, "develop")
    if r.returncode:
        return None, f"no se pudo crear {rama}: {r.stderr.strip()[:200]}"
    def en_plan(o):
        d = o.setdefault("ramas", {}).setdefault(rid, {})
        d.setdefault("original", original)
        d["nombre"] = rama
    state.update_json(os.path.join(state.plan_dir(plan["id"]), "plan.json"), en_plan)
    return rama, None


def main(argv):
    try:
        return _main(argv)
    except (paths.NoWorkspace, repos._manifest.ManifestError) as e:
        return fail_exit(3, f"workspace de Arkana: {e}")


def _main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    pid, tid = argv[1], argv[2]
    try:
        plan = state.load_json(os.path.join(state.plan_dir(pid), "plan.json"))
        tarea = state.load_json(os.path.join(state.plan_dir(pid), "tareas", f"{tid}.json"))
    except FileNotFoundError:
        return fail_exit(3, f"no existe el plan {pid} o la tarea {tid}")
    # --- precondiciones ---
    for marca, cod, msg in (("STOP", 7, "hay una parada pedida (run/STOP)"), ("PAUSE", 7, "el pipeline esta en pausa (run/PAUSE)"),
                            ("STOP-FORCE", 7, "hay una parada forzosa pendiente (run/STOP-FORCE)")):
        if os.path.exists(os.path.join(state.run_dir(), marca)):
            return fail_exit(cod, msg)
    if plan["estado"] != "en_ejecucion":
        return fail_exit(3, f"el plan esta en estado '{plan['estado']}', debe estar en_ejecucion")
    if not state.plan_approval_ok(pid):
        return fail_exit(3, "el contenido del plan no coincide con el aprobado (hay que volver a aprobarlo)")
    net_ok, net_det = repos.net_preflight()
    if not net_ok:                                                       # el trabajo y el commit son locales (rama del plan, sin fetch ni push): se avisa y se sigue
        print(f"WARN|red|sin VPN o sin DNS ({net_det}): el worker se lanza igual, el trabajo y el commit son locales; sin red no habra fetch ni push", file=sys.stderr)
    w = live_worker()
    if w:
        return fail_exit(3, f"ya hay un worker vivo (pid {w['pid']}, tarea {w['plan']}/{w['tarea']}): solo se ejecuta uno a la vez")
    if tarea["estado"] not in ("pendiente", "lista"):
        return fail_exit(3, f"la tarea {tid} esta en estado '{tarea['estado']}'")
    if not state.task_ready(tarea, state.load_tasks(pid)):
        return fail_exit(3, f"la tarea {tid} tiene dependencias sin completar")
    pol = state.load_policy()
    ef = state.effective_limits(pol, plan.get("politica"), tarea.get("limites"))
    cont = plan.get("contadores", {})
    if len(plan["tareas"]) > ef["max_tasks"]:
        return fail_exit(6, f"el plan tiene {len(plan['tareas'])} tareas (maximo {ef['max_tasks']})")
    if tarea["intentos"] >= ef["max_attempts_per_task"]:
        return fail_exit(6, f"la tarea {tid} ya uso sus {ef['max_attempts_per_task']} intentos")
    restante = ef["total_budget_credits"] - cont.get("gasto_credits", 0)
    if restante <= 0:
        return fail_exit(6, f"presupuesto total agotado ({cont.get('gasto_credits', 0):.2f} de {ef['total_budget_credits']} creditos)")
    if cont.get("inicio_ts") and (time.time() - cont["inicio_ts"]) / 60 >= ef["max_duration_min"]:
        return fail_exit(6, f"duracion maxima del plan alcanzada ({ef['max_duration_min']} min)")
    repo_ruta = repos.repo_path(tarea["repo"])
    if not repos.is_repo(repo_ruta):
        return fail_exit(3, f"la ruta del repo {tarea['repo']} no es un repositorio git: {repo_ruta}")
    if not repos.is_clean(repo_ruta):
        return fail_exit(3, f"el repo {tarea['repo']} tiene cambios sin commitear: se necesita el arbol limpio")
    lectura_extra = [repos.repo_path(r) for r in (tarea.get("contexto") or {}).get("repos_lectura", []) if r != tarea["repo"]]
    # --- preparacion (a partir de aqui se modifican cosas) ---
    rama, err = prepare_branch(plan, tarea, repo_ruta)
    if err:
        return fail_exit(3, err)
    if tarea["estado"] == "pendiente":
        state.transition_task(pid, tid, "lista", "script", "dependencias cumplidas")
    intento = tarea["intentos"] + 1
    state.update_json(os.path.join(state.plan_dir(pid), "tareas", f"{tid}.json"), lambda o: o.update(intentos=intento))
    snapshot.save(pid, tid, intento, "antes")
    logs = os.path.join(state.plan_dir(pid), "logs")
    os.makedirs(logs, exist_ok=True)
    mensajes = inbox.for_task(pid, tarea)
    with open(os.path.join(PLUGIN, "schemas", "informe.schema.json"), encoding="utf-8") as f:
        esquema = json.dumps(json.load(f), ensure_ascii=False)
    prompt = build_prompt(plan, tarea, intento, repo_ruta, ef, rama, mensajes, esquema)
    with open(os.path.join(logs, f"{tid}.{intento}.prompt.md"), "w", encoding="utf-8") as f:
        f.write(prompt)
    if mensajes:                                                         # entrega registrada: en el estado del plan y en cada mensaje
        fallos = [m["id"] for m in mensajes if not inbox.mark("delivered", m["id"], tarea["repo"], pid, tid)[0]]
        state.log_event(pid, "script", "mensajes_entregados", tid, f"{len(mensajes)} mensajes al worker", ids=[m["id"] for m in mensajes], sin_marcar=fallos)
        if fallos:
            print(f"WARN|mensajes|entrega no anotada en la mensajería para {len(fallos)} mensajes (¿arkana-messaging instalada?)", file=sys.stderr)
    copilot = os.environ.get("ARKANA_AGENTIC_COPILOT_BIN", "copilot")
    state.ensure_base_dir()
    os.makedirs(state.run_dir(), exist_ok=True)
    home_w = os.path.join(state.run_dir(), "worker-home")                # fuera del temporal del sistema y con modo 700: contiene la autenticacion
    shutil.rmtree(home_w, ignore_errors=True)
    err_home = prepare_home(home_w)
    if err_home:
        shutil.rmtree(home_w, ignore_errors=True)
        return fail_exit(3, err_home)
    allow, deny = worker_rules(repo_ruta, tarea["perfil"], lectura_extra, home_w, (tarea.get("autorizado") or {}).get("rutas_protegidas", []))
    args = [copilot, "-p", prompt, "--output-format", "json", "--no-ask-user", "--no-custom-instructions", "--no-auto-update", "--disallow-temp-dir",
            "--disable-builtin-mcps", "--log-level", "none", "--available-tools", ",".join(tools_for(tarea["perfil"]))]
    for r in allow:
        args += ["--allow-tool", r]
    for r in deny:
        args += ["--deny-tool", r]
    for d in lectura_extra:
        args += ["--add-dir", d]
    if os.environ.get("ARKANA_AGENTIC_MODEL"):
        args += ["--model", os.environ["ARKANA_AGENTIC_MODEL"]]
    args += ["--reasoning-effort", os.environ.get("ARKANA_AGENTIC_EFFORT") or "low"]
    cmd = ["timeout", "--kill-after=10", str(int(ef["timeout_s"]))] + args
    ruta_salida, ruta_error = os.path.join(logs, f"{tid}.{intento}.salida.log"), os.path.join(logs, f"{tid}.{intento}.error.log")
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, _signal_handler)
    inicio = time.time()
    run = stream.Run()
    max_turnos = int(ef["max_turns"])
    try:
        with open(ruta_salida, "wb") as so, open(ruta_error, "wb") as se:
            proc = subprocess.Popen(cmd, cwd=repo_ruta, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=se, start_new_session=True, env=worker_env(home_w))
            _signal_state["pgid"] = proc.pid
            worker = {"pid": proc.pid, "pgid": proc.pid, "plan": pid, "tarea": tid, "intento": intento, "inicio": state.now_iso(),
                      "inicio_ts": inicio, "owner_pid": detect_owner(), "launcher_pid": os.getpid(),
                      "marcador": os.path.basename(copilot), "limite_s": int(ef["timeout_s"]) + 15, "repo": tarea["repo"]}
            state.save_json(os.path.join(state.run_dir(), "worker.json"), worker)
            state.transition_task(pid, tid, "en_curso", "script", f"worker lanzado (intento {intento}, pid {proc.pid}, rama {rama})")
            state.add_counter(pid, "tareas_lanzadas")
            subprocess.Popen([sys.executable, os.path.join(HERE, "watchdog.py")], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True, env=dict(os.environ))
            excedido = False
            for linea in proc.stdout:                                    # el JSONL se supervisa mientras se genera: el limite de turnos se aplica aqui
                so.write(linea)
                so.flush()
                if run.feed(linea.decode("utf-8", errors="replace")) == "assistant.turn_start" and run.turnos > max_turnos and not excedido:
                    excedido = True
                    kill_worker(worker, "turnos")
            rc = proc.wait()
    finally:
        shutil.rmtree(home_w, ignore_errors=True)
    dur = round(time.time() - inicio, 1)
    # --- despues de la ejecucion ---
    matada = None
    try:
        k = state.load_json(os.path.join(state.run_dir(), "killed.json"))
        if k.get("pid") == proc.pid:
            matada = k.get("motivo")
    except (FileNotFoundError, ValueError):
        pass
    if _signal_state["recibida"] and not matada:
        matada = "senal_al_lanzador"
    try:
        with open(ruta_error, encoding="utf-8", errors="replace") as f:
            cola_error = f.read()[-500:]
    except OSError:
        cola_error = ""
    snapshot.save(pid, tid, intento, "despues")
    resultado = run.resultado()
    raw = {"intento": intento, "exit_code": rc, "killed_by": matada, "duracion_s": dur, "resultado": resultado,
           "presupuesto_credits": ef["budget_credits"], "stderr_cola": cola_error, "rama": rama}
    state.save_json(os.path.join(state.plan_dir(pid), "informes", f"{tid}.{intento}.raw.json"), raw)
    if isinstance(resultado.get("creditos"), (int, float)):
        state.add_counter(pid, "gasto_credits", float(resultado["creditos"]))
    for f in ("worker.json", "killed.json") + (("STOP-FORCE",) if matada == "stop_force" else ()):
        try:
            os.unlink(os.path.join(state.run_dir(), f))
        except FileNotFoundError:
            pass
    if matada == "stop_force":
        state.transition_task(pid, tid, "cancelada", "script", "parada forzosa del worker")
        print(f"OK|launch|{tid} cancelada por stop --force ({dur}s)")
        return 7
    if matada in ("dueno_muerto", "senal_al_lanzador", "tiempo_watchdog"):
        state.transition_task(pid, tid, "interrumpida", "script", f"worker detenido: {matada}")
        print(f"OK|launch|{tid} interrumpida ({matada}, {dur}s)")
        return 0
    state.render_status_line(pid)
    print(f"OK|launch|{tid} intento {intento} termino (exit {rc}, {dur}s); falta 'finish'")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
