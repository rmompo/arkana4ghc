"""Modelo R/E/W (permissions.py) y estado de la guardia sobre un workspace de laboratorio. La aplicación a cada herramienta se prueba en test_hooks.py (`TestGuardia`)."""
from pathlib import Path
import json
import os
import subprocess
import sys
import unittest

import environment as E
import test_layout as TL

sys.path.insert(0, os.path.join(E.SCRIPTS, "lib"))
import permissions as P  # noqa: E402
from arkana_core import manifest  # noqa: E402


class PLab(TL.Lab):
    def __enter__(self):
        super().__enter__()
        E.seed(self.arkana, self.ws)
        self.w = manifest.load(self.arkana)
        self.copilot_home = os.path.join(self.home_dir, ".copilot")
        return self

    def habilitar(self, plugin="arkana-workspace@arkana", valor=True, **extra):
        os.makedirs(self.copilot_home, exist_ok=True)
        Path(self.copilot_home, "settings.json").write_text(json.dumps(dict({"enabledPlugins": {plugin: valor}}, **extra)))


class TestEsperado(unittest.TestCase):
    def test_matriz_del_modelo(self):
        with PLab() as lab:
            m = P.matrix(lab.w)
            self.assertEqual(set(m), set(lab.w.aliases()))
            for a, row in m.items():
                self.assertEqual(row[a], "REW", a)                         # diagonal
                self.assertEqual(row["arkana"], "REW", a)                  # todos REW sobre ARKANA
                self.assertEqual(row[".credentials"], "xxx", a)            # nadie toca las credenciales
                self.assertEqual(row["agentic-state"], "Rxx", a)           # nadie edita el estado de agentic
            self.assertTrue(all(c == "REW" for c in m["arkana"].values() if c != "xxx" and c != "Rxx"))
            self.assertEqual(m["arkana"]["api"], "REW")
            self.assertEqual(m["api"]["docs"], "Rxx")
            self.assertEqual(m["app"]["app-web"], "Rxx")                  # app no edita sus anidados
            self.assertEqual(m["app-web"]["app"], "R··")                  # el contenedor: solo lectura, sin deny que tape lo propio

    def test_sin_reglas_ask_ni_de_shell_ni_de_claude(self):
        with PLab() as lab:
            for actor in lab.w.aliases():
                e = P.expected(lab.w, actor)
                self.assertEqual(set(e), {"allow", "deny"}, actor)
                self.assertTrue(all(r.startswith(("Read(//", "Edit(//", "Write(//")) for k in e.values() for r in k), actor)

    def test_formato_de_ruta_absoluta(self):
        self.assertEqual(P.fmt("Read", "/a/b"), "Read(///a/b/**)".replace("///", "//"))
        self.assertEqual(P.fmt("Edit", "/a/b", False), "Edit(//a/b)")


class TestEvaluador(unittest.TestCase):
    def test_deny_gana_a_ask_y_ask_a_allow(self):
        r = {"allow": ["Edit(//a/**)"], "ask": ["Edit(//a/b/**)"], "deny": ["Edit(//a/b/c/**)"]}
        self.assertEqual(P.decide(r, "Edit", "/a/x"), "allow")
        self.assertEqual(P.decide(r, "Edit", "/a/b/x"), "ask")
        self.assertEqual(P.decide(r, "Edit", "/a/b/c/x"), "deny")

    def test_edit_cubre_write_pero_no_al_reves(self):
        self.assertEqual(P.decide({"allow": ["Edit(//a/**)"]}, "Write", "/a/x"), "allow")
        self.assertIsNone(P.decide({"allow": ["Write(//a/**)"]}, "Edit", "/a/x"))

    def test_recursiva_o_exacta(self):
        self.assertIsNone(P.decide({"allow": ["Read(//a/f)"]}, "Read", "/a/f/g"))
        self.assertEqual(P.decide({"allow": ["Read(//a/f)"]}, "Read", "/a/f"), "allow")

    def test_sintaxis_de_rutas(self):
        self.assertEqual(P.parse("Read(//x/y/**)"), ("Read", "/x/y", True))
        self.assertIsNone(P.parse("Read(~/z/**)"))
        self.assertIsNone(P.parse("Read(/home/x/**)"))
        self.assertIsNone(P.parse("Bash(ls *)"))

    def test_celdas(self):
        self.assertEqual(P.cell({"allow": ["Read(//a/**)"], "ask": ["Edit(//a/**)"], "deny": ["Write(//a/**)"]}, "/a/x"), "Rex")

    def test_la_matriz_muestra_solo_las_letras_concedidas(self):
        """`Rxx` → `R`, `R··` → `R`, `xxx` → vacío; el modelo interno y el --json conservan las tres posiciones."""
        self.assertEqual([P.shown(c) for c in ("REW", "Rxx", "R··", "xxx", "Rex", "RE·")], ["REW", "R", "R", "", "Re", "RE"])


class TestEstadoDeLaGuardia(unittest.TestCase):
    def kinds(self, lab, actor="api"):
        return {k for k, _ in P.diff(lab.w, actor)}

    def test_con_el_plugin_habilitado_y_la_guardia_registrada_no_hay_problemas(self):
        with PLab() as lab:
            lab.habilitar()
            old = os.environ.get("COPILOT_HOME")
            os.environ["COPILOT_HOME"] = lab.copilot_home
            try:
                self.assertEqual(P.diff(lab.w, "api"), [])
            finally:
                os.environ.pop("COPILOT_HOME") if old is None else os.environ.__setitem__("COPILOT_HOME", old)

    def test_plugin_deshabilitado_o_con_hooks_desactivados_es_fallo(self):
        with PLab() as lab:
            old = os.environ.get("COPILOT_HOME")
            os.environ["COPILOT_HOME"] = lab.copilot_home
            try:
                self.assertEqual(self.kinds(lab), set())                         # sin ajustes no se asume nada: el plugin puede venir de --plugin-dir
                lab.habilitar(valor=False)
                self.assertEqual(self.kinds(lab), {"plugin-desactivado"})
                lab.habilitar(disableAllHooks=True)
                self.assertEqual(self.kinds(lab), {"hooks-desactivados"})
            finally:
                os.environ.pop("COPILOT_HOME") if old is None else os.environ.__setitem__("COPILOT_HOME", old)
            self.assertTrue(all(P.STATUS_OF[k] == "FAIL" for k in ("plugin-desactivado", "hooks-desactivados", "sin-guardia", "sonda")))

    def test_la_sonda_detecta_una_guardia_que_no_deniega(self):
        with PLab() as lab:
            lab.habilitar()
            import guard
            original = guard.check_path
            guard.check_path = lambda *a, **k: (None, "")
            old = os.environ.get("COPILOT_HOME")
            os.environ["COPILOT_HOME"] = lab.copilot_home
            try:
                self.assertIn("sonda", self.kinds(lab))
            finally:
                guard.check_path = original
                os.environ.pop("COPILOT_HOME") if old is None else os.environ.__setitem__("COPILOT_HOME", old)


class TestCli(unittest.TestCase):
    def run_cli(self, lab, *a):
        return subprocess.run([sys.executable, "-I", os.path.join(E.SCRIPTS, "lib", "permissions.py"), *a, "--home", lab.arkana],
                              capture_output=True, text=True, env=dict(os.environ, HOME=lab.home_dir, COPILOT_HOME=os.path.join(lab.home_dir, ".copilot")))

    def test_matriz_md_y_json_y_estado(self):
        with PLab() as lab:
            r = self.run_cli(lab, "matrix", "--format", "md")
            self.assertIn("| ARKANA |", r.stdout); self.assertIn("`R`", r.stdout); self.assertNotIn("Rxx", r.stdout); self.assertNotIn("·", r.stdout)
            self.assertEqual(json.loads(self.run_cli(lab, "matrix", "--json").stdout)["api"]["api"], "REW")
            self.assertEqual(self.run_cli(lab, "status").returncode, 0)          # sin ajustes no se asume nada
            lab.habilitar(valor=False)
            self.assertEqual(self.run_cli(lab, "status").returncode, 1)          # plugin deshabilitado en el HOME de pruebas
            lab.habilitar()
            self.assertEqual(self.run_cli(lab, "status").returncode, 0)
            self.assertEqual(self.run_cli(lab, "matrix", "--component", "nada").returncode, 3)

    def test_ya_no_existe_apply(self):
        with PLab() as lab:
            self.assertNotEqual(self.run_cli(lab, "apply").returncode, 0)        # Copilot no lee permisos de ficheros: no se genera nada


class TestReferenciaSoloLectura(unittest.TestCase):
    def referencia(self, lab, alias="api", **extra):
        f = os.path.join(lab.arkana, ".arkana", "core", "workspace.json")
        d = json.loads(Path(f).read_text())
        next(c for c in d["components"] if c["alias"] == alias).update(mode="reference", **extra)
        d["schema"] = 2
        Path(f).write_text(json.dumps(d))
        lab.w = manifest.load(lab.arkana)

    def test_sobre_un_componente_de_referencia_solo_lectura_para_todos_incluidos_arkana_y_el(self):
        with PLab() as lab:
            self.referencia(lab)
            m = P.matrix(lab.w)
            for actor, row in m.items():
                self.assertEqual(row["api"], "Rxx", actor)                   # ARKANA, él mismo y los demás: R con deny Edit
            self.assertEqual(m["api"]["arkana"], "REW")                      # lo que él puede hacer sobre los demás no cambia
            self.assertEqual(m["app"]["app"], "REW")

    def test_lo_que_no_es_referencia_no_cambia(self):
        with PLab() as lab:
            antes = P.matrix(lab.w)
            self.referencia(lab, "docs")
            despues = P.matrix(lab.w)
            for actor in antes:
                for dest in antes[actor]:
                    if dest != "docs":
                        self.assertEqual(antes[actor][dest], despues[actor][dest], (actor, dest))


if __name__ == "__main__":
    unittest.main()
