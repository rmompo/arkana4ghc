"""paths.py: ubicación de los metadatos (.arkana de la carpeta de ARKANA) y sin tocar ~/.copilot."""
from pathlib import Path
import json
import os
import tempfile
import unittest

import common  # noqa: F401  (pone scripts/lib en sys.path)
import launch
import paths


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.tmp.name, "home")
        self.shared = os.path.join(self.tmp.name, "shared")
        os.makedirs(os.path.join(self.home, ".copilot")); os.makedirs(self.shared)
        self._env = dict(os.environ)
        for k in ("ARKANA_HOME", "ARKANA_PLUGINS_DIR", "ARKANA_AGENTIC_DIR"):
            os.environ.pop(k, None)
        os.environ["HOME"] = self.home
        os.environ["ARKANA_HOME"] = self.shared

    def tearDown(self):
        os.environ.clear(); os.environ.update(self._env); self.tmp.cleanup()


class TestNombreDeCarpeta(Base):
    """La carpeta de ARKANA se reconoce por su contenido, no por su nombre; `arkana` vale como hermana de un repo git."""
    def _crear(self, nombre):
        d = os.path.join(self.tmp.name, nombre)
        os.makedirs(os.path.join(d, ".arkana"))
        Path(os.path.join(d, ".arkana", "arkana.json")).write_text("{}")
        return os.path.realpath(d)

    def _aislado(self, cwd):
        for k in ("ARKANA_HOME",):
            os.environ.pop(k, None)
        import importlib.util
        import subprocess
        subprocess.run(["git", "init", "-q", cwd], check=True)
        spec = importlib.util.spec_from_file_location("paths_aislado", os.path.join(os.path.dirname(paths.__file__), "paths.py"))
        aislado = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(aislado)
        aislado.__file__ = os.path.join(self.tmp.name, "fuera", "paths.py")        # sin ancestro que sea ARKANA
        return aislado

    def test_hermana_arkana(self):
        d = self._crear("arkana"); repo = os.path.join(self.tmp.name, "api"); os.makedirs(repo)
        self.assertEqual(self._aislado(repo).arkana_dir(cwd=repo), d)


class TestRutas(Base):
    def test_carpeta_por_defecto_en_la_de_arkana(self):
        self.assertEqual(paths.plugins_dir(), os.path.join(os.path.realpath(self.shared), ".arkana"))

    def test_arkana_plugins_dir_manda(self):
        os.environ["ARKANA_PLUGINS_DIR"] = "/tmp/x"
        self.assertEqual(paths.plugins_dir(), "/tmp/x")
        self.assertEqual(paths.item("core/workspace.json"), "/tmp/x/core/workspace.json")

    def test_sin_nada_se_usa_la_carpeta_nueva(self):
        self.assertEqual(paths.item("arkana-agentic"), os.path.join(paths.plugins_dir(), "arkana-agentic"))

    def test_item_cuelga_siempre_de_la_carpeta_arkana(self):
        self.assertEqual(paths.item("core/workspace.json"), os.path.join(paths.plugins_dir(), "core", "workspace.json"))


class TestManifiesto(Base):
    def escribir_manifiesto(self, ws):
        import json
        st = os.path.join(self.shared, ".arkana")
        os.makedirs(os.path.join(st, "core"))
        Path(os.path.join(st, "arkana.json")).write_text(json.dumps({"schema_version": 1, "root": ".."}))
        Path(os.path.join(st, "core", "workspace.json")).write_text(json.dumps({"schema": 1, "arkana": {"alias": "ARKANA", "path": "shared"},
                   "components": [{"alias": "api", "type": "maven", "path": "back"}, {"alias": "docs", "type": "docs", "path": "d"}]}))

    def test_arkana_home_manda(self):
        otra = os.path.join(self.tmp.name, "otra"); os.makedirs(otra)
        os.environ["ARKANA_HOME"] = otra
        # (el tearDown de Base restaura el entorno completo, incluido el ARKANA_HOME por defecto de common.py)
        self.assertEqual(paths.arkana_dir(), os.path.realpath(otra))

    def test_los_repos_salen_del_manifiesto_cuando_existe(self):
        import repos
        self.escribir_manifiesto(self.tmp.name)
        raiz = os.path.dirname(self.shared)
        self.assertEqual(repos.repo_path("api"), os.path.join(raiz, "back"))
        self.assertEqual(repos.repo_path("docs"), os.path.join(raiz, "d"))

    def test_sin_manifiesto_los_repos_fallan_con_un_error_claro(self):
        import repos
        with self.assertRaises(repos._manifest.ManifestError):
            repos._workspace()
        self.assertFalse(hasattr(repos, "REPO_IDS"))                       # no queda ninguna lista de repos en el código
        self.assertFalse(hasattr(repos, "DEFAULT_PATHS"))

    def test_sin_workspace_localizable_no_hay_ruta_por_defecto(self):
        for k in ("ARKANA_HOME",):
            os.environ.pop(k, None)
        fake = os.path.join(self.tmp.name, "plugin-instalado", "scripts", "lib", "paths.py")   # un plugin instalado fuera de un repo de Arkana
        os.makedirs(os.path.dirname(fake))
        import importlib.util
        spec = importlib.util.spec_from_file_location("paths_aislado", os.path.join(os.path.dirname(paths.__file__), "paths.py"))
        aislado = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(aislado)
        aislado.__file__ = fake
        with self.assertRaises(aislado.NoWorkspace):
            aislado.arkana_dir(cwd=self.tmp.name)


class TestIntegracion(Base):
    def test_el_estado_de_agentic_usa_la_carpeta_nueva(self):
        import state
        self.assertEqual(state.base_dir(), os.path.join(paths.plugins_dir(), "arkana-agentic"))
        os.environ["ARKANA_AGENTIC_DIR"] = "/tmp/otro"
        self.assertEqual(state.base_dir(), "/tmp/otro")

    def test_el_worker_no_puede_leer_ni_editar_los_metadatos(self):
        meta = paths.plugins_dir()
        allow, deny = launch.worker_rules("/home/x/repo", "edicion", [], "/home/x/aislado")
        for r in (f"read({meta}/**)", f"write({meta}/**)", f"read({meta}/.credentials)", f"write({meta}/.credentials)",
                  "read(/home/x/aislado/**)", "write(/home/x/aislado/**)", "read(/home/x/repo/.env*)", "read(/home/x/repo/**/.env*)",
                  "write(/home/x/repo/.git/**)", "write(/home/x/repo/AGENTS.md)", "write(/home/x/repo/.github/hooks/**)"):
            self.assertIn(r, deny)
        self.assertEqual(allow, ["read(/home/x/repo/**)", "write(/home/x/repo/**)"])

    def test_perfil_de_lectura_no_escribe_y_los_repos_extra_son_de_solo_lectura(self):
        allow, deny = launch.worker_rules("/r/a", "lectura", ["/r/b"], "/h")
        self.assertEqual(allow, ["read(/r/a/**)", "read(/r/b/**)"])
        self.assertIn("write(/r/b/**)", deny); self.assertIn("read(/r/b/.env*)", deny)
        self.assertEqual(launch.tools_for("lectura"), ["view", "glob", "grep"])
        self.assertNotIn("bash", launch.tools_for("edicion") + launch.tools_for("lectura"))

    def test_enlaces_simbolicos_que_salen_del_repo_se_deniegan_y_se_detectan_al_cambiar(self):
        import snapshot
        repo, fuera = os.path.join(self.tmp.name, "repo"), os.path.join(self.tmp.name, "fuera")
        os.makedirs(os.path.join(repo, "src")); os.makedirs(fuera)
        os.symlink(fuera, os.path.join(repo, "src", "enlace"))
        os.symlink(os.path.join(repo, "src"), os.path.join(repo, "interno"))
        enlace = os.path.join(repo, "src", "enlace")
        self.assertEqual(launch.escaping_links(repo), [enlace])
        _, deny = launch.worker_rules(repo, "edicion", [], "/h")
        for r in (f"read({enlace})", f"read({enlace}/**)", f"write({enlace})", f"write({enlace}/**)"):
            self.assertIn(r, deny)
        antes = snapshot.build_manifest(repo)
        self.assertIn(os.path.join("src", "enlace"), antes)
        os.remove(enlace); os.symlink(fuera + "x", enlace)
        despues = snapshot.build_manifest(repo)
        self.assertNotEqual(antes[os.path.join("src", "enlace")], despues[os.path.join("src", "enlace")])

    def test_lo_autorizado_en_un_gate_levanta_solo_esa_denegacion(self):
        _, deny = launch.worker_rules("/r/a", "edicion", [], "/h", authorized=["AGENTS.md", ".git/**"])
        self.assertNotIn("write(/r/a/AGENTS.md)", deny)
        self.assertIn("write(/r/a/.git/**)", deny)                           # solo se pueden autorizar las notas de instrucciones

    def test_el_worker_arranca_con_un_home_sin_carpetas_de_confianza_y_sin_hooks(self):
        real = os.path.join(self.tmp.name, "real"); os.makedirs(real)
        with open(os.path.join(real, "config.json"), "w") as f:
            json.dump({"trustedFolders": ["/x"], "authTokens": {"h": "t"}, "lastLoggedInUser": "u"}, f)
        dest = os.path.join(self.tmp.name, "aislado")
        self.assertIsNone(launch.prepare_home(dest, real))
        with open(os.path.join(dest, "config.json")) as f:
            cfg = json.load(f)
        self.assertNotIn("trustedFolders", cfg); self.assertEqual(cfg["authTokens"], {"h": "t"})
        self.assertEqual(oct(os.stat(os.path.join(dest, "config.json")).st_mode & 0o777), "0o600")
        with open(os.path.join(dest, "settings.json")) as f:
            self.assertIs(json.load(f)["disableAllHooks"], True)

    def test_sin_poder_interpretar_la_configuracion_no_se_arranca(self):
        real = os.path.join(self.tmp.name, "real"); os.makedirs(real)
        with open(os.path.join(real, "config.json"), "w") as f:
            f.write("{roto")
        self.assertIn("no se arranca", launch.prepare_home(os.path.join(self.tmp.name, "a2"), real))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "a2", "config.json")))

    def test_el_entorno_del_worker_esta_filtrado(self):
        os.environ["SECRET_TOKEN"] = "x"; os.environ["ARKANA_ALGO"] = "1"
        env = launch.worker_env("/h/aislado")
        self.assertNotIn("SECRET_TOKEN", env)
        self.assertEqual((env["HOME"], env["COPILOT_HOME"], env["ARKANA_WORKER"], env["ARKANA_ALGO"]), ("/h/aislado", "/h/aislado", "1", "1"))


if __name__ == "__main__":
    unittest.main()
