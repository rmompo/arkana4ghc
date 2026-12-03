"""Hooks de Arkana para Copilot CLI: directrices de la pieza al modelo (`additionalContext`) y estado de sesión, guardia `preToolUse` y BRIEF a demanda; solo local; nada en workers ni fuera de un workspace."""
import importlib.util
from pathlib import Path
import json
import re
import os
import subprocess
import sys
import unittest

import environment as E
import test_credentials as TC

HOOK = os.path.join(E.SCRIPTS, "hooks.py")


def hook(lab, sub, cwd, env=None, **ev):
    """Lanza `hooks.py <sub>` con un evento camelCase de Copilot por stdin."""
    ev = dict({"cwd": cwd, "sessionId": "s-1", "timestamp": 1}, **ev)
    return subprocess.run([sys.executable, "-I", HOOK, sub], input=json.dumps(ev), capture_output=True, text=True,
                          env=dict(lab.env, COPILOT_HOME=os.path.join(lab.home_dir, ".copilot"), **(env or {})), cwd=cwd, timeout=30)


def run(lab, cwd, env=None, **ev):
    return hook(lab, "session-start", cwd, env, **ev)


def brief_text(lab, cwd=None):
    """Salida de `hooks.py brief` (el BRIEF a demanda)."""
    r = subprocess.run([sys.executable, "-I", HOOK, "brief", "--home", lab.arkana], capture_output=True, text=True,
                       env=dict(lab.env, COPILOT_HOME=os.path.join(lab.home_dir, ".copilot")), cwd=cwd or lab.ws, stdin=subprocess.DEVNULL, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout


def ctx_of(r):
    return json.loads(r.stdout).get("additionalContext", "") if r.stdout else ""


def migrada(lab):
    """Marca la instalación del laboratorio como ya migrada (registro del proyecto en el layout que esperan los plugins)."""
    wj(os.path.join(lab.arkana, "arkana-project.json"), {"schema_version": 1, "layout": 4, "workspace": {"id": "x", "name": "t"}, "components": []})


def wj(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f)


class TestVigilanciaYLayoutEnElBrief(unittest.TestCase):
    def sesion(self, lab):
        return brief_text(lab)

    def test_un_componente_sin_vigilar_no_sale_en_git_pending(self):
        with TC.CLab() as lab:
            migrada(lab)
            app = os.path.join(lab.ws, "app")
            subprocess.run(["git", "init", "-q", app], check=True)
            with open(os.path.join(app, "nuevo.txt"), "w") as f:
                f.write("x")
            self.assertRegex(self.sesion(lab), r"\d\. APP \(")
            f = os.path.join(lab.arkana, ".arkana", "core", "workspace.json")
            d = json.load(open(f, encoding="utf-8"))
            for c in d["components"]:
                if c["alias"] == "app":
                    c["watch"] = False
            d["schema"] = 2
            wj(f, d)
            self.assertNotRegex(self.sesion(lab), r"\d\. APP \(")                       # sin vigilar: sus cambios no cuentan

    def test_repo_en_un_layout_mas_nuevo_dice_que_hay_que_actualizar_el_plugin(self):
        with TC.CLab() as lab:
            wj(os.path.join(lab.arkana, "arkana-project.json"), {"schema_version": 1, "layout": 99, "workspace": {"id": "x", "name": "t"}, "components": []})
            m = self.sesion(lab)
            self.assertIn("layout 99", m)
            self.assertIn("actualiza el plugin", m)
            self.assertNotIn("/arkana-evolve:apply", m.split("\n")[0])                       # el aviso no manda aplicar nada: manda actualizar

    def test_en_el_layout_conocido_no_hay_aviso(self):
        with TC.CLab() as lab:
            wj(os.path.join(lab.arkana, "arkana-project.json"), {"schema_version": 1, "layout": 5, "workspace": {"id": "x", "name": "t"}, "components": []})
            self.assertNotIn("layout", self.sesion(lab))


class TestSeccionTodo(unittest.TestCase):
    def tareas(self, lab, tareas):
        wj(os.path.join(lab.arkana, ".arkana", "arkana-todo", "todos.json"), {"version": 1, "next": 99, "tareas": tareas})

    def brief(self, lab):
        return brief_text(lab)

    def test_lista_las_activas_ordenadas_por_prioridad_con_estado_vencimiento_y_componente(self):
        with TC.CLab() as lab:
            migrada(lab)
            t = lambda i, titulo, **kw: dict({"id": i, "titulo": titulo, "estado": "pending", "prioridad": "medium", "vence": "", "componente": "*"}, **kw)
            self.tareas(lab, [t("t-001", "Sin fecha"), t("t-002", "Urgente", prioridad="high", vence="2099-01-01", componente="api"),
                              t("t-003", "Atrasada", vence="2000-01-01"), t("t-004", "Hecha", estado="done"), t("t-005", "Borrada", estado="removed"),
                              t("t-006", "Bloqueada", estado="blocked", prioridad="low"), t("t-007", "Legado", estado="open", prioridad="normal", componente=""),
                              t("t-008", "Rechazada", estado="rejected")])
            m = self.brief(lab)
            self.assertIn("\n### TODOS\n", m)
            self.assertIn("1. [AT-002] (high, API, vence 2099-01-01) Urgente\n2. [AT-003] (medium, *, ⚠ vencida 2000-01-01) Atrasada\n3. [AT-001] (medium, *) Sin fecha\n"
                          "4. [AT-007] (medium, *) Legado\n5. [AT-006] (low, *, blocked) Bloqueada\n", m)
            for oculta in ("Hecha", "Borrada", "Rechazada"):
                self.assertNotIn(oculta, m)
            self.assertIn("- /arkana-todo:list         - active tasks grouped by status, with priority and due date", m)

    def notas(self, lab, notas):
        wj(os.path.join(lab.arkana, ".arkana", "arkana-note", "notes.json"), {"version": 1, "next": 99, "notas": notas})

    def test_las_notas_activas_salen_en_el_brief_y_en_el_quick_start(self):
        with TC.CLab() as lab:
            migrada(lab)
            n = lambda i, titulo, **kw: dict({"id": i, "titulo": titulo, "estado": "active", "componente": "*", "modificada": "2026-01-01"}, **kw)
            self.notas(lab, [n("n-001", "Vieja"), n("n-002", "Reciente", modificada="2026-06-01", componente="api"), n("n-003", "Borrada", estado="removed")])
            m = self.brief(lab)
            self.assertIn("\n### NOTES\n1. [AN-002] (API) Reciente\n2. [AN-001] (*) Vieja\n", m)
            self.assertNotIn("Borrada", m)
            self.assertIn("- /arkana-note:list         - your notes (add one with /arkana-note:add)", m)

    def test_las_notas_van_despues_de_todos_y_antes_de_git_y_salen_todas(self):
        with TC.CLab() as lab:
            migrada(lab)
            app = os.path.join(lab.ws, "app")
            with open(os.path.join(app, "nuevo.txt"), "w") as f:
                f.write("x")
            self.tareas(lab, [{"id": "t-001", "titulo": "Algo", "estado": "pending", "prioridad": "medium"}])
            self.notas(lab, [{"id": f"n-{i:03d}", "titulo": f"Nota {i}", "estado": "active", "modificada": f"2026-01-{i:02d}"} for i in range(1, 9)])
            m = self.brief(lab)
            self.assertLess(m.index("### TODOS"), m.index("### NOTES")); self.assertLess(m.index("### NOTES"), m.index("### GIT (pending)"))
            self.assertIn("1. [AN-008] (*) Nota 8\n", m); self.assertIn("8. [AN-001] (*) Nota 1\n", m)      # todas, las modificadas más recientemente primero
            self.assertNotIn("more", m)

    def test_sin_notas_no_hay_seccion_ni_linea_en_el_quick_start(self):
        with TC.CLab() as lab:
            migrada(lab)
            self.tareas(lab, [{"id": "t-001", "titulo": "Algo", "estado": "pending", "prioridad": "medium"}])
            m = self.brief(lab)
            self.assertNotIn("NOTES", m); self.assertNotIn("/arkana-note:list", m)

    def test_las_tareas_de_varios_componentes_salen_con_todos_ellos(self):
        with TC.CLab() as lab:
            migrada(lab)
            base = {"estado": "pending", "prioridad": "medium", "vence": ""}
            self.tareas(lab, [dict(base, id="t-001", titulo="Varias", componente=["app", "api"]), dict(base, id="t-002", titulo="Texto", componente="api"),
                              dict(base, id="t-003", titulo="Todas", componente=["*"]), dict(base, id="t-004", titulo="Sin campo")])
            m = self.brief(lab)
            self.assertIn("1. [AT-001] (medium, APP, API) Varias", m) if False else self.assertIn("[AT-001] (medium, APP, API) Varias", m)
            self.assertIn("[AT-002] (medium, API) Texto", m)                                     # el texto de versiones anteriores se sigue leyendo
            self.assertIn("[AT-003] (medium, *) Todas\n", m); self.assertIn("[AT-004] (medium, *) Sin campo\n", m)      # * y sin campo: se muestra *

    def test_sin_nada_pendiente_no_hay_brief_salvo_forzado(self):
        sys.path[:0] = [os.path.join(E.SCRIPTS, "_core"), os.path.join(E.SCRIPTS, "lib")]
        import brief as B
        self.assertIsNone(B.brief([], [], None))                                                    # sin nada: nada
        forzado = B.brief([], [], None, force=True)                                                 # a demanda: siempre, aunque solo lleve el QUICK START
        self.assertIn("### QUICK START", forzado)
        for seccion in ("### TODO", "### NOTES", "### GIT", "### MESSAGING", "### ORCHESTRATION"):
            self.assertNotIn(seccion, forzado)

    def test_el_hook_de_sesion_no_calcula_ni_inyecta_el_brief(self):
        with TC.CLab() as lab:
            migrada(lab)
            wj(os.path.join(lab.arkana, ".arkana", "arkana-todo", "todos.json"), {"version": 1, "next": 2, "tareas": [{"id": "t-001", "titulo": "Pendiente", "estado": "pending", "prioridad": "medium", "componente": ["*"]}]})
            out = json.loads(run(lab, os.path.join(lab.ws, "app")).stdout)
            self.assertEqual(sorted(out), ["additionalContext"])                                    # solo contexto del modelo: Copilot no muestra nada al usuario (D-08)
            self.assertNotIn("QUICK START", out["additionalContext"]); self.assertNotIn("Pendiente", out["additionalContext"])

    def test_la_cabecera_es_una_caja_de_40_y_el_quick_start_va_en_columnas(self):
        with TC.CLab() as lab:
            migrada(lab)
            m = self.brief(lab)
            lineas = m.split("\n")
            self.assertEqual(lineas[0], "")                                                       # salto de línea inicial intencionado
            self.assertEqual(lineas[1:4], ["*" * 40, "*" * 12 + " [ARKANA] BRIEF " + "*" * 12, "*" * 40])
            self.assertEqual({len(l) for l in lineas[1:4]}, {40})
            self.assertEqual(lineas[4:6], ["", "### QUICK START"])
            qs = lineas[6:lineas.index("", 6)]
            self.assertTrue(len(qs) >= 5)
            for l in qs:
                self.assertTrue(l.startswith("- /arkana-"), l)
                if len(l.split(" - ")[0]) <= 2 + 25:                                              # los comandos cortos alinean el « - » en la misma columna
                    self.assertEqual(l[27:30], " - ", l)
            self.assertIn("- /arkana-workspace:config  - set tool versions", qs)
            self.assertNotIn("Use '", m)

    def test_todos_y_notas_listan_todo_con_ids_en_mayusculas(self):
        with TC.CLab() as lab:
            migrada(lab)
            self.tareas(lab, [{"id": f"t-{i:03d}", "titulo": f"Tarea {i}", "estado": "pending", "prioridad": "critical" if i == 1 else "medium", "componente": ["m3wa"]} for i in range(1, 13)])
            wj(os.path.join(lab.arkana, ".arkana", "arkana-note", "notes.json"), {"version": 1, "next": 99, "notas": [
                {"id": f"n-{i:03d}", "titulo": f"Nota {i}", "estado": "active" if i != 4 else "removed", "componente": "*", "modificada": f"2026-02-{i:02d}"} for i in range(1, 11)]})
            m = self.brief(lab)
            self.assertEqual(len(re.findall(r"^\d+\. \[AT-\d+\]", m, re.M)), 12)                  # las 12, sin recortar
            self.assertIn("1. [AT-001] (critical, M3WA) Tarea 1\n", m); self.assertIn("12. [AT-012] (medium, M3WA) Tarea 12\n", m)
            self.assertEqual(len(re.findall(r"^\d+\. \[AN-\d+\]", m, re.M)), 9)                   # las 10 menos la eliminada
            self.assertNotIn("Nota 4", m); self.assertNotIn("more", m)
            self.assertNotRegex(m, r"\[t-\d+\]|\[n-\d+\]|\[T-\d+\]|\[N-\d+\]")                     # siempre AT-NNN y AN-NNN, en mayúsculas

    def test_las_referencias_son_AT_y_AN_tambien_con_datos_del_formato_anterior(self):
        with TC.CLab() as lab:
            migrada(lab)
            base = {"estado": "pending", "prioridad": "medium", "vence": "", "componente": ["*"]}
            self.tareas(lab, [dict(base, id="t-014", titulo="Antigua"), dict(base, id="AT-015", titulo="Nueva"), dict(base, id="T-7", titulo="Corta")])
            wj(os.path.join(lab.arkana, ".arkana", "arkana-note", "notes.json"), {"version": 1, "next": 30, "notas": [
                {"id": "n-023", "titulo": "Vieja", "estado": "active", "modificada": "2026-01-01"}, {"id": "AN-024", "titulo": "Nueva", "estado": "active", "modificada": "2026-01-02"}]})
            m = self.brief(lab)
            for esperado in ("[AT-014] (medium, *) Antigua", "[AT-015] (medium, *) Nueva", "[AT-007] (medium, *) Corta", "[AN-023] (*) Vieja", "[AN-024] (*) Nueva"):
                self.assertIn(esperado, m)
            self.assertNotRegex(m, r"\[[TN]-\d+\]|\[[tn]-\d+\]")                                   # nunca el formato anterior

    def test_orden_de_las_secciones(self):
        with TC.CLab() as lab:
            migrada(lab)
            app = os.path.join(lab.ws, "app")
            subprocess.run(["git", "init", "-q", app], check=True)
            with open(os.path.join(app, "nuevo.txt"), "w") as f:
                f.write("x")
            self.tareas(lab, [{"id": "t-001", "titulo": "Algo", "estado": "open", "prioridad": "normal"}])
            wj(os.path.join(lab.arkana, ".arkana", "arkana-messaging", "state", "index.json"), {"messages": {
                "N1": {"de": "arkana", "para": ["app"], "tipo": "task", "estado": "open"}}})
            m = self.brief(lab)
            pos = [m.index(x) for x in ("### QUICK START", "### MESSAGING", "### TODOS", "### GIT (pending)")]
            self.assertEqual(pos, sorted(pos), m)                                               # QUICK START, MESSAGING, TODO y luego GIT
            self.assertTrue(m.startswith("\n" + "*" * 40 + "\n" + "*" * 12 + " [ARKANA] BRIEF " + "*" * 12 + "\n" + "*" * 40 + "\n\n### QUICK START\n"), m)

    def test_lista_todas_las_tareas_sin_recortar(self):
        with TC.CLab() as lab:
            migrada(lab)
            self.tareas(lab, [{"id": f"t-{i:03d}", "titulo": f"Tarea {i}", "estado": "open", "prioridad": "normal"} for i in range(1, 9)])
            m = self.brief(lab)
            self.assertIn("1. [AT-001] (medium, *) Tarea 1\n", m); self.assertIn("8. [AT-008] (medium, *) Tarea 8\n", m)
            self.assertNotIn("more", m)                                                           # sin «... and N more»: salen todas

    def test_sin_tareas_abiertas_no_hay_seccion_ni_brief(self):
        with TC.CLab() as lab:
            migrada(lab)
            self.tareas(lab, [{"id": "t-001", "titulo": "Hecha", "estado": "done", "prioridad": "normal"}])
            m = self.brief(lab)
            self.assertNotIn("### TODOS", m)
            self.assertNotIn("/arkana-todo:list", m)

    def test_fichero_roto_o_ausente_no_rompe_el_hook(self):
        with TC.CLab() as lab:
            migrada(lab)
            p = os.path.join(lab.arkana, ".arkana", "arkana-todo", "todos.json")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write("{no es json")
            self.assertNotIn("### TODOS", self.brief(lab))

    def test_quick_start_incluye_ingest_y_evolve(self):
        with TC.CLab() as lab:
            migrada(lab)
            self.tareas(lab, [{"id": "t-001", "titulo": "Algo", "estado": "open", "prioridad": "normal"}])
            m = self.brief(lab)
            self.assertIn("- /arkana-knowledge:ingest  - turn what is waiting in arkana-incoming/ into notes and documents", m)
            self.assertIn("- /arkana-evolve:check      - check whether this installation needs migrations", m)


class TestComandoBrief(unittest.TestCase):
    """`hooks.py brief`: el BRIEF a demanda (lo usa /arkana-workspace:brief)."""
    def brief(self, lab, *extra, cwd=None, home=None):
        return subprocess.run([sys.executable, "-I", HOOK, "brief", *extra, *(["--home", lab.arkana] if home is None else [])], capture_output=True, text=True,
                              env=lab.env, cwd=cwd or lab.ws, stdin=subprocess.DEVNULL, timeout=30)

    def test_imprime_el_mismo_brief_que_el_hook(self):
        with TC.CLab() as lab:
            migrada(lab)
            self.tareas = None
            wj(os.path.join(lab.arkana, ".arkana", "arkana-todo", "todos.json"), {"version": 1, "next": 2, "tareas": [{"id": "t-001", "titulo": "Pendiente", "estado": "pending", "prioridad": "high", "componente": ["*"]}]})
            r = self.brief(lab)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(r.stdout.startswith("\n" + "*" * 40 + "\n"), r.stdout)
            self.assertIn("### TODOS\n1. [AT-001] (high, *) Pendiente", r.stdout)
            self.assertEqual(r.stdout, brief_text(lab))                                          # determinista: lo mismo con el mismo estado

    def test_se_localiza_desde_el_directorio_actual_y_da_siempre_el_quick_start(self):
        with TC.CLab() as lab:
            migrada(lab)
            r = subprocess.run([sys.executable, "-I", HOOK, "brief"], capture_output=True, text=True, env=dict(lab.env, ARKANA_HOME=lab.arkana), cwd=lab.ws, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("### QUICK START", r.stdout)

    def test_fuera_de_un_workspace_falla_con_codigo_3_sin_traza(self):
        with TC.CLab() as lab:
            fuera = os.path.join(lab.root, "fuera"); os.makedirs(fuera)
            env = {k: v for k, v in lab.env.items() if not k.startswith("ARKANA_")}
            r = subprocess.run([sys.executable, "-I", HOOK, "brief"], capture_output=True, text=True, env=env, cwd=fuera, timeout=30)
            self.assertEqual(r.returncode, 3)
            self.assertIn("FAIL|workspace|", r.stderr); self.assertNotIn("Traceback", r.stderr)


class TestHookEstado(unittest.TestCase):
    def test_resumen_con_cambios_plan_y_mensajes(self):
        with TC.CLab() as lab:
            migrada(lab)
            app = os.path.join(lab.ws, "app")
            subprocess.run(["git", "init", "-q", app], check=True)
            with open(os.path.join(app, "nuevo.txt"), "w") as f:
                f.write("x")
            st = os.path.join(lab.arkana, ".arkana")
            os.makedirs(os.path.join(st, "arkana-agentic", "state", "planes", "P1"), exist_ok=True)
            with open(os.path.join(st, "arkana-agentic", "state", "actual"), "w") as f:
                f.write("P1")
            wj(os.path.join(st, "arkana-agentic", "state", "planes", "P1", "plan.json"), {"id": "P1", "estado": "en_ejecucion", "contadores": {"gasto_credits": 0.4}})
            wj(os.path.join(st, "arkana-messaging", "state", "index.json"), {"messages": {
                "N261103-0001-aaaa": {"de": "arkana", "para": ["app"], "tipo": "notice", "estado": None},
                "N261103-0002-bbbb": {"de": "arkana", "para": ["app"], "tipo": "task", "estado": "open"},
                "N261103-0003-cccc": {"de": "arkana", "para": ["app"], "tipo": "notice", "estado": "deleted"},
                "N261103-0004-dddd": {"de": "arkana", "para": ["app"], "tipo": "notice", "estado": None, "repeticion": "repeat", "vigencia": "vigente"},
                "N261103-0005-eeee": {"de": "api", "para": ["app"], "tipo": "notice", "estado": None, "repeticion": "repeat", "vigencia": "propuesto"},
                "N261103-0006-ffff": {"de": "arkana", "para": ["app"], "tipo": "task", "estado": "open", "confirmaciones": {"app": "done"}}}})
            wj(os.path.join(st, "arkana-messaging", "state", "read", "app.json"), {"ids": {"N261103-0001-aaaa": "x"}})
            m = brief_text(lab, app)
            self.assertTrue(m.startswith("\n" + "*" * 40 + "\n"), m)
            self.assertIn("### GIT (pending)\n", m)
            self.assertRegex(m, r"\d\. APP \(\S+\)")
            self.assertIn("### MESSAGING\n1. APP (1 tasks, 1 repeat)", m)
            self.assertIn("plan P1 (en_ejecucion, 0.40 credits)", m)
            self.assertIn("### QUICK START", m)
            usos = [l for l in m.split("### QUICK START\n")[1].splitlines()]
            orden = ["/arkana-workspace:config", "/arkana-workspace:check", "/arkana-workspace:fix", "/arkana-messaging:query --unread",
                     "/arkana-workspace:sync", "/arkana-workspace:status", "/arkana-agentic:status"]
            pos = [next(i for i, l in enumerate(usos) if f"- {c} " in l) for c in orden]
            self.assertEqual(pos, sorted(pos), usos)                            # config → check → fix, y luego lo del día
            self.assertTrue(m.endswith("\n"), repr(m[-40:]))                    # línea en blanco final
            self.assertNotIn(lab.root, m)

    def test_silencio_sin_nada_que_decir_en_worker_y_fuera_de_workspace(self):
        with TC.CLab() as lab:
            r = run(lab, os.path.join(lab.ws, "app"), env={"ARKANA_WORKER": "1"})
            self.assertEqual((r.returncode, r.stdout), (0, ""))
            r = run(lab, lab.root, env={"ARKANA_HOME": ""})
            self.assertEqual((r.returncode, r.stdout), (0, ""))


class TestAvisoDeMigracion(unittest.TestCase):
    def test_avisa_al_modelo_si_el_layout_es_anterior_y_no_si_esta_al_dia(self):
        with TC.CLab() as lab:
            c = ctx_of(run(lab, os.path.join(lab.ws, "app")))
            self.assertTrue(c.startswith("[ARKANA] ⚠ Instalación en layout 0; esta versión necesita 4. Ejecuta /arkana-evolve:apply."), c)
            self.assertIn("Directrices para APP", c)                                         # el aviso va delante, sin quitar las directrices
            migrada(lab)
            c = ctx_of(run(lab, os.path.join(lab.ws, "app")))
            self.assertNotIn("Instalación en layout", c)
            self.assertIn("Directrices para APP", c)


class TestHookDirectrices(unittest.TestCase):
    ctx = staticmethod(ctx_of)

    def test_inyecta_las_directrices_de_la_pieza_del_cwd_sin_ficheros_en_el_repo(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            r = run(lab, app)
            self.assertEqual(sorted(json.loads(r.stdout)), ["additionalContext"])
            c = ctx_of(r)
            self.assertIn("[Arkana] Directrices para APP", c)
            self.assertIn("No instales herramientas ni paquetes", c)
            self.assertIn("tampoco el trailer que Copilot CLI añade", c)            # D-10, capa 1
            self.assertIn("Conventional Commits con dos puntos", c)                 # formato por defecto
            self.assertIn("chore(app):", c)
            self.assertNotIn("CLAUDE", c)                                           # nada de Claude en lo que ve el repo
            for f in ("CLAUDE.md", "CLAUDE.local.md", "ARKANA.local.md", "AGENTS.md"):          # y el hook no escribe ningún fichero de instrucciones
                self.assertFalse(os.path.exists(os.path.join(app, f)), f)

    def test_cada_pieza_recibe_la_suya_y_arkana_tambien(self):
        with TC.CLab() as lab:
            f = os.path.join(lab.arkana, ".arkana", "core", "workspace.json")
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            for c in d["components"]:
                if c["alias"] == "api":
                    c["commit_format"] = "ia4d"
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            self.assertIn("**IA4D**", self.ctx(run(lab, os.path.join(lab.ws, "api"))))
            self.assertIn("Directrices para ARKANA", self.ctx(run(lab, lab.arkana)))
            sub = os.path.join(lab.ws, "app", "src", "ui")
            os.makedirs(sub, exist_ok=True)
            self.assertIn("Directrices para APP-UI", self.ctx(run(lab, sub)))      # la pieza más específica

    def test_las_notas_locales_se_inyectan_con_tope_y_solo_si_existen(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            self.assertNotIn("Notas locales", self.ctx(run(lab, app)))
            with open(os.path.join(app, "ARKANA.local.md"), "w", encoding="utf-8") as fh:
                fh.write("Los tests se lanzan con `npm run test:ci`.\n")
            c = self.ctx(run(lab, app))
            self.assertIn("## Notas locales de este repo (ARKANA.local.md)", c)
            self.assertIn("npm run test:ci", c)
            with open(os.path.join(app, "ARKANA.local.md"), "w", encoding="utf-8") as fh:
                fh.write("x" * 20000)
            c = self.ctx(run(lab, app))
            self.assertIn("(notas recortadas)", c)
            self.assertLess(len(c), 12000)

    def test_sin_directrices_en_worker_ni_fuera_de_una_pieza(self):
        with TC.CLab() as lab:
            self.assertEqual(run(lab, os.path.join(lab.ws, "app"), env={"ARKANA_WORKER": "1"}).stdout, "")
            self.assertEqual(run(lab, lab.root).stdout, "")                         # cwd fuera de todas las piezas


class TestEstadoDeSesion(unittest.TestCase):
    """D-09: directrices al empezar, y de nuevo solo si la sesión no las tiene o tras una compactación."""
    def test_prompt_no_repite_lo_que_ya_dio_session_start(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            self.assertIn("Directrices para APP", ctx_of(run(lab, app)))
            self.assertEqual(hook(lab, "prompt", app, prompt="hola").stdout, "")

    def test_prompt_inyecta_si_no_hubo_session_start_y_solo_una_vez(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            self.assertIn("Directrices para APP", ctx_of(hook(lab, "prompt", app, prompt="hola")))
            self.assertEqual(hook(lab, "prompt", app, prompt="otra").stdout, "")

    def test_tras_pre_compact_el_siguiente_prompt_reinyecta_una_vez(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            run(lab, app)
            r = hook(lab, "pre-compact", app, trigger="manual")
            self.assertEqual((r.returncode, r.stdout), (0, ""))
            self.assertIn("Directrices para APP", ctx_of(hook(lab, "prompt", app, prompt="sigue")))
            self.assertEqual(hook(lab, "prompt", app, prompt="y ahora").stdout, "")

    def test_session_start_siempre_inyecta_tambien_al_reanudar(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            for src in ("new", "resume", "startup"):
                self.assertIn("Directrices para APP", ctx_of(run(lab, app, source=src)), src)

    def test_sesiones_distintas_son_independientes_y_el_id_se_sanea(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            run(lab, app, sessionId="a")
            self.assertIn("Directrices", ctx_of(hook(lab, "prompt", app, sessionId="b", prompt="x")))
            self.assertEqual(hook(lab, "prompt", app, sessionId="../../etc/x", prompt="x").returncode, 0)
            datos = os.path.join(lab.home_dir, ".copilot", "plugin-data", "arkana-workspace", "sessions")
            self.assertTrue(all(os.path.dirname(os.path.join(datos, n)) == datos for n in os.listdir(datos)))
            self.assertFalse(os.path.exists(os.path.join(lab.home_dir, "etc")))

    def test_en_un_worker_no_hay_estado_ni_salida(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            for sub in ("session-start", "prompt", "pre-compact"):
                self.assertEqual(hook(lab, sub, app, env={"ARKANA_WORKER": "1"}).stdout, "")
            self.assertFalse(os.path.exists(os.path.join(lab.home_dir, ".copilot", "plugin-data")))


def decision(r):
    return json.loads(r.stdout) if r.stdout else {}


class TestGuardia(unittest.TestCase):
    """`preToolUse`: el modelo R/E/W de permissions.py aplicado a cada herramienta (toolName en minúsculas, toolArgs como objeto)."""
    def pre(self, lab, cwd, tool, env=None, **args):
        r = hook(lab, "pre-tool-use", cwd, env, toolName=tool, toolArgs=args, toolCallId="c1")
        self.assertEqual(r.returncode, 0, r.stderr)
        return decision(r)

    def test_edita_lo_propio_y_lee_lo_ajeno_sin_opinion(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            self.assertEqual(self.pre(lab, app, "edit", path=os.path.join(app, "src", "a.txt")), {})
            self.assertEqual(self.pre(lab, app, "view", path=os.path.join(lab.ws, "api", "pom.xml")), {})
            self.assertEqual(self.pre(lab, app, "edit", path=os.path.join(lab.arkana, "x.md")), {})            # ARKANA es de lectura y escritura para todos

    def test_deniega_editar_otro_componente_con_motivo_y_acepta_rutas_relativas(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            d = self.pre(lab, app, "edit", path=os.path.join(lab.ws, "api", "A.java"))
            self.assertEqual(d["permissionDecision"], "deny")
            self.assertIn("rew-grants", d["permissionDecisionReason"])
            self.assertEqual(self.pre(lab, app, "create", path="../api/Nuevo.java")["permissionDecision"], "deny")
            self.assertEqual(self.pre(lab, app, "str_replace_editor", file_path="../api/x")["permissionDecision"], "deny")      # nombre desconocido de escritura
            self.assertEqual(self.pre(lab, app, "apply_patch", input="*** Begin Patch\n*** Update File: ../api/x\n@@\n-a\n+b\n*** End Patch")["permissionDecision"], "deny")

    def test_el_componente_no_edita_los_anidados_en_su_carpeta(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            self.assertEqual(self.pre(lab, app, "edit", path=os.path.join(app, "src", "web", "x.ts"))["permissionDecision"], "deny")
            web = os.path.join(app, "src", "web")
            self.assertEqual(self.pre(lab, web, "edit", path=os.path.join(web, "x.ts")), {})

    def test_arkana_edita_cualquier_componente_salvo_estado_agentic_y_credenciales(self):
        with TC.CLab() as lab:
            self.assertEqual(self.pre(lab, lab.arkana, "edit", path=os.path.join(lab.ws, "api", "A.java")), {})
            st = os.path.join(lab.arkana, ".arkana")
            self.assertEqual(self.pre(lab, lab.arkana, "edit", path=os.path.join(st, "arkana-agentic", "state", "actual"))["permissionDecision"], "deny")

    def test_las_credenciales_no_se_leen_ni_se_escriben_ni_por_shell(self):
        with TC.CLab() as lab:
            cred = os.path.join(lab.arkana, ".arkana", ".credentials")
            for cwd in (lab.arkana, os.path.join(lab.ws, "app")):
                for tool in ("view", "edit", "create"):
                    self.assertEqual(self.pre(lab, cwd, tool, path=cred)["permissionDecision"], "deny", tool)
                self.assertEqual(self.pre(lab, cwd, "bash", command=f"cat {cred}")["permissionDecision"], "deny")
            self.assertEqual(self.pre(lab, lab.arkana, "bash", command="cat .arkana/.credentials | head")["permissionDecision"], "deny")

    def test_credenciales_ofuscadas_volcados_y_enlaces_simbolicos(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            for cmd in ("cat .arkana/.cred*", 'cat .arkana/.cr""edentials', "cat .arkana/.[c]redentials", "bash ../arkana/arkana-exec.sh K -- printenv", "git credential fill"):
                self.assertEqual(self.pre(lab, lab.arkana, "bash", command=cmd).get("permissionDecision"), "deny", cmd)
            enlace = os.path.join(lab.ws, "app", "cred-link")
            os.symlink(os.path.join(lab.arkana, ".arkana", ".credentials"), enlace)
            self.assertEqual(self.pre(lab, app, "view", path=enlace)["permissionDecision"], "deny")
            self.assertEqual(self.pre(lab, lab.arkana, "bash", command="git status"), {})

    def test_payload_invalido_deniega_y_sin_guardia_solo_pasan_lecturas(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            r = subprocess.run([sys.executable, "-I", HOOK, "pre-tool-use"], input="{no es json", capture_output=True, text=True,
                               env=dict(lab.env, COPILOT_HOME=os.path.join(lab.home_dir, ".copilot")), cwd=app, timeout=30)
            self.assertEqual(json.loads(r.stdout)["permissionDecision"], "deny")
            spec = importlib.util.spec_from_file_location("arkana_hooks", HOOK)
            mod = importlib.util.module_from_spec(spec)
            sys.path.insert(0, E.SCRIPTS)
            spec.loader.exec_module(mod)
            self.assertTrue(mod.FALLBACK_READS >= {"view", "grep", "glob"})
            self.assertFalse(mod.FALLBACK_READS & {"bash", "edit", "create"})

    def test_shell_deniega_escribir_fuera_del_ambito_y_deja_pasar_lo_demas(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            for cmd in ("echo x > ../api/a.txt", "rm -rf ../api/target", "cp a.txt ../api/", "sed -i s/a/b/ ../api/pom.xml", "touch ../api/x && ls",
                        "cd ../api && git add -A", "tee ../api/log < a", "cat a >> /" + os.path.join(lab.ws, "api", "z").lstrip("/")):
                self.assertEqual(self.pre(lab, app, "bash", command=cmd).get("permissionDecision"), "deny", cmd)
            for cmd in ("ls ../api", "cat ../api/pom.xml", "echo x > a.txt", "git status", "cp ../api/pom.xml ./copia.xml", "cd ../api && git log | head",
                        "python3 -c 'print(1)' > out.txt", "grep -r 'a > b' ../api", "cat <<'EOF' > ok.txt\ntexto > ../api/no-es-redireccion\nEOF"):
                self.assertEqual(self.pre(lab, app, "bash", command=cmd), {}, cmd)

    def test_commit_con_co_authored_by_se_deniega_para_todos(self):
        with TC.CLab() as lab:
            msg = 'git commit -m "feat(app): x\n\nCo-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"'
            for cwd in (os.path.join(lab.ws, "app"), lab.arkana):
                d = self.pre(lab, cwd, "bash", command=msg)
                self.assertEqual(d["permissionDecision"], "deny")
                self.assertIn("Co-authored-by", d["permissionDecisionReason"])
            self.assertEqual(self.pre(lab, lab.arkana, "bash", command='git commit -m "feat(app): x"'), {})
            self.assertEqual(self.pre(lab, lab.arkana, "bash", command="echo Co-authored-by: x > nota.txt"), {})      # solo los commits

    def test_arkana_no_lanza_copilot_p_pero_los_componentes_si(self):
        with TC.CLab() as lab:
            self.assertEqual(self.pre(lab, lab.arkana, "bash", command='copilot -p "haz algo" --allow-tool=read')["permissionDecision"], "deny")
            self.assertEqual(self.pre(lab, lab.arkana, "bash", command="copilot --version"), {})
            self.assertEqual(self.pre(lab, os.path.join(lab.ws, "app"), "bash", command='copilot -p "hola"'), {})

    def test_las_decisiones_humanas_de_agentic_piden_confirmacion(self):
        with TC.CLab() as lab:
            for cmd in ("bash agentic.sh plan approve P1", "agentic.sh integrate merge P1", "bash x/agentic.sh policy set a b", "agentic.sh reject P1 t1"):
                self.assertEqual(self.pre(lab, lab.arkana, "bash", command=cmd)["permissionDecision"], "ask", cmd)
            self.assertEqual(self.pre(lab, lab.arkana, "bash", command="agentic.sh status"), {})

    def test_la_guardia_tambien_se_aplica_en_un_worker(self):
        with TC.CLab() as lab:
            d = self.pre(lab, os.path.join(lab.ws, "app"), "edit", env={"ARKANA_WORKER": "1"}, path=os.path.join(lab.ws, "api", "A.java"))
            self.assertEqual(d["permissionDecision"], "deny")

    def test_sin_workspace_o_con_herramientas_desconocidas_no_opina(self):
        with TC.CLab() as lab:
            self.assertEqual(self.pre(lab, lab.root, "edit", env={"ARKANA_HOME": ""}, path="/tmp/x"), {})
            app = os.path.join(lab.ws, "app")
            self.assertEqual(self.pre(lab, app, "web_fetch", url="https://example.com"), {})
            self.assertEqual(self.pre(lab, app, "skill", skill="x"), {})
            self.assertEqual(self.pre(lab, app, "edit"), {})                                                      # sin ruta

    def test_toolargs_como_texto_json_tambien_se_entiende(self):
        with TC.CLab() as lab:
            r = hook(lab, "pre-tool-use", os.path.join(lab.ws, "app"), toolName="edit", toolArgs=json.dumps({"path": os.path.join(lab.ws, "api", "A.java")}))
            self.assertEqual(decision(r)["permissionDecision"], "deny")

    def test_error_interno_deniega_escrituras_y_shell_y_deja_pasar_lecturas(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            with open(os.path.join(lab.arkana, ".arkana", "core", "workspace.json"), "w") as f:
                f.write("{roto")
            for tool, args in (("edit", {"path": "a"}), ("bash", {"command": "ls"})):
                d = self.pre(lab, app, tool, **args)
                self.assertEqual(d["permissionDecision"], "deny", tool)
                self.assertIn("error interno", d["permissionDecisionReason"])
            self.assertEqual(self.pre(lab, app, "view", path="a"), {})
            log = os.path.join(lab.home_dir, ".copilot", "plugin-data", "arkana-workspace", "guard-errors.log")
            self.assertTrue(os.path.isfile(log))

    def conceder(self, lab, *a):
        r = subprocess.run([sys.executable, "-I", os.path.join(E.SCRIPTS, "lib", "permissions.py"), "grant", "--actor", "app", "--target", "api", *a, "--home", lab.arkana],
                           cwd=lab.arkana, capture_output=True, text=True, env=dict(os.environ, HOME=lab.home_dir))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_grant_permite_editar_escribir_y_shell_en_el_target_y_deniega_lo_demas(self):
        with TC.CLab() as lab:
            app, api = os.path.join(lab.ws, "app"), os.path.join(lab.ws, "api")
            self.assertEqual(self.pre(lab, app, "edit", path=os.path.join(api, "A.java"))["permissionDecision"], "deny")
            self.conceder(lab, "--tools", "R,E,W")
            for tool in ("edit", "create"):
                self.assertEqual(self.pre(lab, app, tool, path=os.path.join(api, "A.java")), {}, tool)
            self.assertEqual(self.pre(lab, app, "bash", command="echo x > ../api/a.txt && touch ../api/b"), {})
            self.assertEqual(self.pre(lab, app, "edit", path=os.path.join(lab.ws, "docs", "d.md"))["permissionDecision"], "deny")      # otro componente: igual
            self.assertEqual(self.pre(lab, app, "edit", path=os.path.join(lab.arkana, ".arkana", ".credentials"))["permissionDecision"], "deny")
            self.assertEqual(self.pre(lab, app, "bash", command="cat ../api/.arkana/.credentials")["permissionDecision"], "deny")

    def test_el_commit_en_el_target_solo_con_commit_y_sin_coautor(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            commit = 'cd ../api && git commit -m "feat(api): x"'
            self.assertEqual(self.pre(lab, app, "bash", command=commit)["permissionDecision"], "deny")                 # sin grant
            self.conceder(lab, "--tools", "R,E,W")
            self.assertEqual(self.pre(lab, app, "bash", command=commit)["permissionDecision"], "deny")                 # grant sin commit
            self.assertEqual(self.pre(lab, app, "bash", command="cd ../api && git status"), {})
            self.conceder(lab, "--tools", "R,E,W", "--commit")
            self.assertEqual(self.pre(lab, app, "bash", command=commit), {})
            self.assertEqual(self.pre(lab, app, "bash", command="git -C ../api add -A"), {})
            self.assertEqual(self.pre(lab, app, "bash", command="cd ../docs && git commit -m x")["permissionDecision"], "deny")   # otro repo
            msg = 'cd ../api && git commit -m "feat(api): x\n\nCo-authored-by: Copilot <1+Copilot@users.noreply.github.com>"'
            self.assertIn("Co-authored-by", self.pre(lab, app, "bash", command=msg)["permissionDecisionReason"])

    def test_un_componente_no_se_concede_permisos_desde_su_carpeta(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            r = subprocess.run([sys.executable, "-I", os.path.join(E.SCRIPTS, "lib", "permissions.py"), "grant", "--actor", "app", "--target", "api", "--tools", "R,E,W",
                                "--home", lab.arkana], cwd=app, capture_output=True, text=True, env=dict(os.environ, HOME=lab.home_dir))
            self.assertEqual(r.returncode, 2)
            self.assertIn("ARKANA", r.stderr)
            self.assertEqual(self.pre(lab, app, "edit", path=os.path.join(lab.ws, "api", "A.java"))["permissionDecision"], "deny")

    def test_la_guardia_falla_cerrada_si_los_grants_son_invalidos(self):
        with TC.CLab() as lab:
            app = os.path.join(lab.ws, "app")
            f = os.path.join(lab.arkana, ".arkana", "core", "workspace.json")
            d = json.loads(Path(f).read_text())
            d["grants"] = [{"actor": "app", "target": "arkana", "tools": ["Edit", "Write"]}]
            Path(f).write_text(json.dumps(d))
            d = self.pre(lab, app, "edit", path=os.path.join(lab.ws, "api", "A.java"))
            self.assertEqual(d["permissionDecision"], "deny")
            self.assertIn("error interno", d["permissionDecisionReason"])


if __name__ == "__main__":
    unittest.main()
