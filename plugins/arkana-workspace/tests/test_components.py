"""components.py (add/edit/remove/list), config.py (jira/tools), status.py/gitstate.py y checks/all.py."""
from pathlib import Path
import json
import os
import subprocess
import sys
import unittest

import environment as E
import test_credentials as TC

sys.path.insert(0, os.path.join(E.SCRIPTS, "lib"))
import gitstate  # noqa: E402
from arkana_core import manifest  # noqa: E402

LIB = os.path.join(E.SCRIPTS, "lib")


def cli(lab, script, *a, cwd=None):
    return subprocess.run([sys.executable, "-I", os.path.join(LIB, script), *a, "--home", lab.arkana], capture_output=True, text=True,
                          env=lab.env, cwd=cwd or lab.ws, stdin=subprocess.DEVNULL, timeout=60)


def ws(lab):
    return manifest.load(lab.arkana)


class TestComponents(unittest.TestCase):
    def test_add_guarda_ruta_relativa_y_el_host_del_remoto(self):
        with TC.CLab() as lab:
            os.makedirs(lab.ws + "/nuevo")
            r = cli(lab, "components.py", "add", "--alias", "nuevo", "--path", lab.ws + "/nuevo", "--type", "node", "--remote", "https://git.example/g/n.git",
                    "--token-ref", "GIT_TOKEN_N", "--tool-version", "node=20.1.0", "--git-email", "yo@x.com")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            b = ws(lab).get("nuevo")
            self.assertEqual((b["path"], b["remote_host"], b["git"]["token_ref"], b["tools"]), ("nuevo", "git.example", "GIT_TOKEN_N", [{"tool": "node", "version": "20.1.0"}]))
            loc = json.loads(Path(lab.arkana + "/.arkana/arkana-workspace/local.json").read_text())
            self.assertEqual(loc["git"]["nuevo"]["email"], "yo@x.com")                 # la identidad va a local.json
            self.assertNotIn("yo@x.com", Path(lab.arkana + "/.arkana/core/workspace.json").read_text())

    def test_rechaza_duplicados_reservados_urls_con_credenciales_y_rutas_repetidas(self):
        with TC.CLab() as lab:
            for args in (["--alias", "app", "--path", "x"], ["--alias", "arkana", "--path", "x"],
                         ["--alias", "n1", "--path", "x", "--remote", "https://u:p@h/g.git"], ["--alias", "n2", "--path", "api"],
                         ["--alias", "Mal Nombre", "--path", "y"], ["--alias", "n3", "--path", "z", "--tool-version", "sinigual"]):
                r = cli(lab, "components.py", "add", *args)
                self.assertEqual(r.returncode, 1, (args, r.stdout))
            self.assertEqual(len(ws(lab).aliases()), 7)

    def test_edit_cambia_solo_lo_indicado_y_deja_copia(self):
        with TC.CLab() as lab:
            antes = ws(lab).get("api")
            r = cli(lab, "components.py", "edit", "--alias", "api", "--develop", "dev2", "--no-vpn")
            self.assertEqual(r.returncode, 0, r.stdout)
            b = ws(lab).get("api")
            self.assertEqual((b["branches"], b["vpn"], b["path"]), ({"main": "main", "develop": "dev2"}, False, antes["path"]))
            self.assertTrue([f for f in os.listdir(lab.arkana + "/.arkana/arkana-workspace/bak") if f.startswith("workspace.json.")])
            self.assertEqual(cli(lab, "components.py", "edit", "--alias", "nada", "--develop", "x").returncode, 1)

    def test_statusline_se_fija_y_se_quita_y_no_vale_para_arkana(self):
        with TC.CLab() as lab:
            self.assertNotIn("statusline", ws(lab).get("api"))
            self.assertEqual(cli(lab, "components.py", "edit", "--alias", "api", "--statusline").returncode, 0)
            self.assertIs(ws(lab).get("api")["statusline"], True)
            self.assertEqual(cli(lab, "components.py", "edit", "--alias", "api", "--no-statusline").returncode, 0)
            self.assertIs(ws(lab).get("api")["statusline"], False)
            self.assertEqual(cli(lab, "components.py", "edit", "--alias", "api", "--develop", "dev3").returncode, 0)
            self.assertIs(ws(lab).get("api")["statusline"], False)                                          # lo demás no la toca
            r = cli(lab, "components.py", "edit", "--alias", "arkana", "--statusline")
            self.assertEqual(r.returncode, 1); self.assertIn("no se aplica a ARKANA", r.stdout)

    def test_remove_pide_confirmacion_y_no_borra_la_carpeta(self):
        with TC.CLab() as lab:
            self.assertEqual(cli(lab, "components.py", "remove", "--alias", "specs").returncode, 1)
            self.assertTrue(ws(lab).has("specs"))
            self.assertEqual(cli(lab, "components.py", "remove", "--alias", "specs", "--dry-run").returncode, 0)
            self.assertTrue(ws(lab).has("specs"))
            self.assertEqual(cli(lab, "components.py", "remove", "--alias", "specs", "--yes").returncode, 0)
            self.assertFalse(ws(lab).has("specs")); self.assertTrue(os.path.isdir(lab.ws + "/specs"))

    def test_no_se_crea_repos_conf_y_git_email_domain_va_al_manifiesto(self):
        with TC.CLab() as lab:
            r = cli(lab, "components.py", "edit", "--alias", "api", "--git-email-domain", "@example.org", "--git-email-domain", "ext.example.org")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(ws(lab).get("api")["git"]["email_domains"], ["example.org", "ext.example.org"])      # se guarda sin la @
            self.assertFalse(os.path.exists(lab.arkana + "/.arkana/core/repos.conf"))                      # el modo antiguo ya no existe
            self.assertNotEqual(cli(lab, "components.py", "edit", "--alias", "api", "--git-email-domain", "no valido").returncode, 0)

    def test_arkana_tiene_sus_propias_directrices_de_commit_como_cualquier_componente(self):
        with TC.CLab() as lab:
            r = cli(lab, "components.py", "edit", "--alias", "arkana", "--commit-format", "conventional", "--git-email-domain", "example.org")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            b = ws(lab).get("arkana")
            self.assertEqual((b["commit_format"], b["git"]["email_domains"]), ("conventional", ["example.org"]))
            for opcion in (("--type", "node"), ("--path", "x"), ("--no-vpn",), ("--tool-version", "node=1")):                      # lo que solo es de los componentes se rechaza
                r = cli(lab, "components.py", "edit", "--alias", "arkana", *opcion)
                self.assertEqual(r.returncode, 1, opcion); self.assertIn("no se aplica a ARKANA", r.stdout)

    def test_list_json(self):
        with TC.CLab() as lab:
            j = json.loads(cli(lab, "components.py", "list", "--json").stdout)
            self.assertEqual([i["id"] for i in j["items"]][:3], ["arkana", "app", "api"])


class TestConfig(unittest.TestCase):
    def test_jira_y_tools(self):
        with TC.CLab() as lab:
            self.assertEqual(cli(lab, "config.py", "jira", "--url", "https://jira.example", "--token-ref", "JIRA_TOKEN").returncode, 0)
            self.assertEqual(ws(lab).data["jira"], {"url": "https://jira.example", "token_ref": "JIRA_TOKEN"})
            self.assertEqual(cli(lab, "config.py", "tools", "--tool", "jdk", "--version", "1.8", "--path", "/opt/jdk").returncode, 0)
            cli(lab, "config.py", "tools", "--tool", "jdk", "--version", "1.8.1")                 # reemplaza, no duplica
            t = json.loads(Path(lab.arkana + "/.arkana/arkana-workspace/tools.json").read_text())["tools"]
            self.assertEqual([x["version"] for x in t if x["tool"] == "jdk"], ["1.8.1"])
            self.assertEqual(cli(lab, "config.py", "tools", "--tool", "x").returncode, 1)         # sin versión

    def test_tools_guarda_paquetes_registros_urls_y_puertos_y_conserva_lo_que_no_se_repite(self):
        with TC.CLab() as lab:
            r = cli(lab, "config.py", "tools", "--tool", "node", "--version", "20.1.0", "--path", "/opt/node", "--package", "@acme/cli@1.2.3",
                    "--registry", "@acme=https://reg.example/npm/", "--check-url", "https://api.example", "--port", "8080", "--port", "3000")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            cli(lab, "config.py", "tools", "--tool", "node", "--version", "20.2.0", "--package", "otro")           # cambia la versión, conserva el resto y suma el paquete
            d = json.loads(Path(lab.arkana + "/.arkana/arkana-workspace/tools.json").read_text())
            n = next(x for x in d["tools"] if x["tool"] == "node")
            self.assertEqual((n["version"], n["path"], n["packages"], n["registries"]), ("20.2.0", "/opt/node", ["@acme/cli@1.2.3", "otro"], {"@acme": "https://reg.example/npm/"}))
            self.assertEqual((d["urls"], d["ports"]), (["https://api.example"], [3000, 8080]))
            self.assertNotEqual(cli(lab, "config.py", "tools", "--package", "x").returncode, 0)                    # --package necesita --tool


class TestGitState(unittest.TestCase):
    def mk(self, lab):
        d = lab.ws + "/gs"; os.makedirs(d)
        env = dict(os.environ, GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")
        g = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True, env=env)
        g("init", "-q", "-b", "develop"); g("commit", "-q", "--allow-empty", "-m", "i")
        return d, g

    def test_limpio_y_sin_remoto_no_pinta_flechas(self):
        with TC.CLab() as lab:
            d, _ = self.mk(lab)
            s = gitstate.state(d)
            self.assertTrue(s["clean"]); self.assertFalse(s["has_remote"])
            self.assertEqual(gitstate.badge(s), " develop ✓ ")

    def test_contadores_locales(self):
        with TC.CLab() as lab:
            d, g = self.mk(lab)
            Path(d + "/a").write_text("1"); Path(d + "/b").write_text("1"); g("add", "a"); g("add", "b"); g("commit", "-q", "-m", "x")
            Path(d + "/a").write_text("2"); Path(d + "/c").write_text("1"); Path(d + "/b").write_text("2"); g("add", "b")
            s = gitstate.state(d)
            self.assertEqual((s["untracked"], s["staged"], s["modified"]), (1, 1, 1))
            self.assertEqual(gitstate.badge(s), " develop ◌1 ✚1 ●1 ")

    def test_remoto_ahead_y_behind_desconocido_o_fresco(self):
        with TC.CLab() as lab:
            d, g = self.mk(lab)
            bare = lab.root + "/o.git"
            subprocess.run(["git", "init", "-q", "--bare", bare], check=True)
            g("remote", "add", "origin", bare); g("push", "-q", "-u", "origin", "develop")
            g("commit", "-q", "--allow-empty", "-m", "otro")
            s = gitstate.state(d)
            self.assertEqual(s["ahead"], 1); self.assertTrue(s["has_remote"])
            os.utime(d + "/.git/FETCH_HEAD") if os.path.exists(d + "/.git/FETCH_HEAD") else open(d + "/.git/FETCH_HEAD", "w").close()
            self.assertEqual(gitstate.state(d)["behind"], 0)                                  # fetch reciente: se sabe
            old = os.stat(d + "/.git/FETCH_HEAD").st_mtime - 3600
            os.utime(d + "/.git/FETCH_HEAD", (old, old))
            s = gitstate.state(d)
            self.assertIsNone(s["behind"]); self.assertEqual(gitstate.badge(s), " develop ⇡1 ⇣? ")

    def test_status_cli(self):
        with TC.CLab() as lab:
            r = cli(lab, "status.py", "--component", "api", "--json")
            j = json.loads(r.stdout)
            self.assertEqual(j["items"][0]["git"]["branch"] in ("master", "main", "develop"), True)
            self.assertEqual(cli(lab, "status.py", "--component", "nada").returncode, 3)


class TestAll(unittest.TestCase):
    def test_agrega_componentes_herramientas_credenciales_y_plugins(self):
        with TC.CLab() as lab:
            plug = lab.root + "/plugins/arkana-demo"; os.makedirs(plug)
            Path(plug + "/arkana-plugin.json").write_text(json.dumps({"plugin": "arkana-demo", "contract": 1, "provides": ["check"], "check": "echo 'FAIL|algo|roto'; echo 'OK|otro|bien'"}))
            r = subprocess.run([sys.executable, "-I", os.path.join(E.SCRIPTS, "checks", "all.py"), "--home", lab.arkana, "--plugins-dir", lab.root + "/plugins", "--component", "docs"],
                               capture_output=True, text=True, env={k: v for k, v in lab.env.items() if k != "NVM_DIR"}, stdin=subprocess.DEVNULL, timeout=90)
            self.assertIn("docs:permisos", r.stdout); self.assertNotIn("tools:jira", r.stdout)               # Jira es opcional: sin bloque `jira` no se comprueba
            self.assertIn("FAIL|arkana-demo:algo|roto", r.stdout); self.assertIn("OK|arkana-demo:otro|bien", r.stdout)
            self.assertEqual(r.returncode, 1)


class TestVigilanciaYVisibilidad(unittest.TestCase):
    """`--watch/--no-watch` y `--statusline/--no-statusline` en cualquier momento; `schema: 2` solo con campos nuevos; aviso de la copia antigua de la statusline."""

    def esquema(self, lab):
        return json.loads(Path(lab.arkana + "/.arkana/core/workspace.json").read_text())["schema"]

    def copia_statusline(self, lab, version):
        d = os.path.join(lab.home_dir, ".copilot", "arkana-statusline", "arkana_core")
        os.makedirs(d, exist_ok=True)
        Path(d, "__init__.py").write_text(f'CORE_VERSION = "{version}"\n')

    def test_edit_cambia_watch_y_statusline_de_un_componente_ya_dado_de_alta(self):
        with TC.CLab() as lab:
            self.assertEqual(self.esquema(lab), 1)
            r = cli(lab, "components.py", "edit", "--alias", "api", "--no-watch", "--no-statusline")
            self.assertEqual(r.returncode, 0, r.stdout)
            b = ws(lab).get("api")
            self.assertEqual((b["watch"], b["statusline"]), (False, False))
            self.assertEqual(self.esquema(lab), 2)                                       # usa un campo de esquema 2: lo declara
            self.assertEqual(cli(lab, "components.py", "edit", "--alias", "api", "--watch", "--statusline").returncode, 0)
            self.assertEqual((ws(lab).get("api")["watch"], ws(lab).get("api")["statusline"]), (True, True))
            self.assertEqual(ws(lab).flags("api")["watch"], True)

    def test_add_acepta_watch(self):
        with TC.CLab() as lab:
            os.makedirs(lab.ws + "/nuevo")
            r = cli(lab, "components.py", "add", "--alias", "nuevo", "--path", lab.ws + "/nuevo", "--no-watch")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertFalse(ws(lab).flags("nuevo")["watch"])

    def test_arkana_no_admite_watch(self):
        with TC.CLab() as lab:
            r = cli(lab, "components.py", "edit", "--alias", "arkana", "--no-watch")
            self.assertEqual(r.returncode, 1)
            self.assertIn("--watch", r.stdout)

    def test_sin_campos_nuevos_el_manifiesto_sigue_en_esquema_1(self):
        with TC.CLab() as lab:
            self.assertEqual(cli(lab, "components.py", "edit", "--alias", "api", "--develop", "dev2", "--no-statusline").returncode, 0)
            self.assertEqual(self.esquema(lab), 1)

    def test_avisa_si_la_copia_de_la_statusline_es_anterior(self):
        with TC.CLab() as lab:
            self.copia_statusline(lab, "1.7.0")
            r = cli(lab, "components.py", "edit", "--alias", "api", "--no-watch")
            self.assertEqual(r.returncode, 0, r.stdout)                                  # es un aviso, no un fallo
            self.assertIn("WARN|statusline|", r.stdout)
            self.assertIn("/arkana-statusline:fix", r.stdout)

    def test_no_avisa_con_la_copia_al_dia_ausente_o_si_no_se_toca_un_campo_nuevo(self):
        from arkana_core import CORE_VERSION
        with TC.CLab() as lab:
            self.assertNotIn("WARN|statusline", cli(lab, "components.py", "edit", "--alias", "api", "--no-watch").stdout)      # sin copia instalada
            self.copia_statusline(lab, CORE_VERSION)
            self.assertNotIn("WARN|statusline", cli(lab, "components.py", "edit", "--alias", "api", "--watch").stdout)          # al día
            self.copia_statusline(lab, "1.0.0")
            self.assertNotIn("WARN|statusline", cli(lab, "components.py", "edit", "--alias", "api", "--develop", "d3").stdout)  # no toca campos nuevos


class TestGitstateSinVigilar(unittest.TestCase):
    def repo(self, d):
        subprocess.run(["git", "init", "-q", "-b", "develop", d], check=True)
        subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@x", "commit", "-q", "--allow-empty", "-m", "i"], check=True)
        Path(d, "nuevo.txt").write_text("x")
        Path(d, "otro.txt").write_text("x")
        subprocess.run(["git", "-C", d, "add", "otro.txt"], check=True)

    def test_sin_vigilar_no_cuentan_los_cambios_del_arbol_ni_los_pendientes_de_bajar(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            self.repo(t)
            s = gitstate.state(t)
            self.assertEqual((s["untracked"], s["staged"], s["clean"]), (1, 1, False))
            s = gitstate.state(t, False)
            self.assertEqual((s["untracked"], s["staged"], s["modified"], s["behind"], s["clean"]), (0, 0, 0, 0, True))
            self.assertEqual(gitstate.badge(s).strip(), "develop ✓")

    def test_paridad_con_la_copia_de_la_statusline(self):
        """El estado git se calcula en dos sitios (gitstate.py y statusline.py): con y sin watch tienen que coincidir."""
        import tempfile
        sys.path.insert(0, os.path.join(E.SCRIPTS, "..", "..", "arkana-statusline", "statusline"))
        import statusline
        keys = ("branch", "untracked", "staged", "modified", "ahead", "behind", "has_remote")
        with tempfile.TemporaryDirectory() as t:
            self.repo(t)
            for watch in (True, False):
                a, b = gitstate.state(t, watch), statusline.git_state(t, watch)
                self.assertEqual({k: a[k] for k in keys}, {k: b[k] for k in keys}, watch)


class TestReferenciaEnComponents(unittest.TestCase):
    def bloque(self, lab, alias="api"):
        return json.loads(Path(lab.arkana + "/.arkana/core/workspace.json").read_text())["components"][[c["alias"] for c in json.loads(Path(lab.arkana + "/.arkana/core/workspace.json").read_text())["components"]].index(alias)]

    def test_mode_ref_y_checks_skip_en_add_y_edit(self):
        with TC.CLab() as lab:
            r = cli(lab, "components.py", "edit", "--alias", "api", "--mode", "reference", "--ref", "v6.2.0", "--checks-skip", "commits", "--checks-skip", "rama")
            self.assertEqual(r.returncode, 0, r.stdout)
            b = self.bloque(lab)
            self.assertEqual((b["mode"], b["ref"], b["checks_skip"]), ("reference", "v6.2.0", ["commits", "rama"]))
            self.assertEqual(json.loads(Path(lab.arkana + "/.arkana/core/workspace.json").read_text())["schema"], 2)
            self.assertEqual(ws(lab).flags("api")["checks_skip"], ["commits", "rama"])
            self.assertEqual(cli(lab, "components.py", "edit", "--alias", "api", "--reset-checks-skip").returncode, 0)
            self.assertNotIn("checks_skip", self.bloque(lab))
            self.assertEqual(ws(lab).flags("api")["checks_skip"], list(manifest.REFERENCE_SKIP))          # vuelve al defecto del modo
            os.makedirs(lab.ws + "/dep")
            self.assertEqual(cli(lab, "components.py", "add", "--alias", "dep", "--path", lab.ws + "/dep", "--mode", "reference", "--ref", "main").returncode, 0)
            self.assertEqual(ws(lab).flags("dep")["mode"], "reference")

    def test_mode_work_devuelve_a_repo_de_trabajo_y_quita_el_ref(self):
        with TC.CLab() as lab:
            cli(lab, "components.py", "edit", "--alias", "api", "--mode", "reference", "--ref", "v1")
            self.assertEqual(cli(lab, "components.py", "edit", "--alias", "api", "--mode", "work").returncode, 0)
            b = self.bloque(lab)
            self.assertNotIn("mode", b)
            self.assertNotIn("ref", b)
            self.assertEqual(ws(lab).flags("api")["mode"], "work")

    def test_rechaza_ref_sin_reference_id_inexistente_y_arkana(self):
        with TC.CLab() as lab:
            r = cli(lab, "components.py", "edit", "--alias", "api", "--ref", "v1")
            self.assertEqual(r.returncode, 1)
            self.assertIn("mode: reference", r.stdout)
            r = cli(lab, "components.py", "edit", "--alias", "api", "--mode", "reference", "--checks-skip", "gitignore_env")
            self.assertEqual(r.returncode, 1)
            self.assertIn("no existen", r.stdout)
            for opcion in (["--mode", "reference"], ["--ref", "v1"], ["--checks-skip", "commits"]):
                self.assertEqual(cli(lab, "components.py", "edit", "--alias", "arkana", *opcion).returncode, 1, opcion)

    def test_los_campos_nuevos_avisan_si_la_statusline_instalada_es_antigua(self):
        d = None
        with TC.CLab() as lab:
            d = os.path.join(lab.home_dir, ".copilot", "arkana-statusline", "arkana_core")
            os.makedirs(d)
            Path(d, "__init__.py").write_text('CORE_VERSION = "1.7.0"\n')
            r = cli(lab, "components.py", "edit", "--alias", "api", "--mode", "reference")
            self.assertIn("WARN|statusline|", r.stdout)


class TestGitstateConRef(unittest.TestCase):
    GIT = dict(os.environ, GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")

    def repo(self, d):
        for a in (["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "i"], ["tag", "v1"], ["commit", "-q", "--allow-empty", "-m", "dos"],
                  ["checkout", "-q", "--detach", "v1"]):
            subprocess.run(["git", "-C", d, *a], check=True, env=self.GIT)

    def test_en_el_ref_la_rama_es_el_ref_y_fuera_de_el_marca_noref_aunque_no_se_vigile(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            self.repo(t)
            s = gitstate.state(t, False, "v1")
            self.assertEqual((s["branch"], s["ref_ok"], s["clean"]), ("v1", True, True))
            self.assertEqual(gitstate.badge(s).strip(), "v1 ✓")
            subprocess.run(["git", "-C", t, "checkout", "-q", "main"], check=True, env=self.GIT)
            s = gitstate.state(t, False, "v1")
            self.assertEqual((s["ref_ok"], s["clean"]), (False, False))                    # HEAD ≠ ref se avisa aunque watch sea False
            self.assertIn("≠ref", gitstate.badge(s))
            self.assertIsNone(gitstate.state(t, True, "no-existe")["ref_ok"])               # el ref no existe: ni ok ni mal
            self.assertEqual(gitstate.state(t)["ref_ok"], None)                            # sin ref no hay comprobación

    def test_paridad_con_la_statusline_con_ref(self):
        import tempfile
        sys.path.insert(0, os.path.join(E.SCRIPTS, "..", "..", "arkana-statusline", "statusline"))
        import statusline
        with tempfile.TemporaryDirectory() as t:
            self.repo(t)
            for ref in (None, "v1", "main", "nada"):
                a, b = gitstate.state(t, False, ref), statusline.git_state(t, False, ref)
                for k in ("branch", "ref_ok", "untracked", "behind"):
                    self.assertEqual(a[k], b[k], (ref, k))


class TestReferenciasEnStatusYHandover(unittest.TestCase):
    def test_status_los_agrupa_aparte_y_handover_lleva_los_campos(self):
        import status as ST
        with TC.CLab() as lab:
            d = lab.path("api") if hasattr(lab, "path") else os.path.join(lab.ws, "api")
            env = dict(os.environ, GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")
            for a in (["commit", "-q", "--allow-empty", "-m", "i"], ["tag", "v1"], ["checkout", "-q", "--detach", "v1"]):
                subprocess.run(["git", "-C", d, *a], check=True, env=env)
            Path(d, "ensuciado.txt").write_text("x")
            cli(lab, "components.py", "edit", "--alias", "api", "--mode", "reference", "--ref", "v1")
            r = cli(lab, "status.py")
            lineas = r.stdout.splitlines()
            ids = [l.split("|")[1] for l in lineas if l.count("|") >= 2 and not l.startswith("RESUMEN")]
            self.assertIn("ref:api", ids)
            self.assertNotIn("api", ids)                                                    # no aparece entre los repos de trabajo
            self.assertEqual(ids[-1], "ref:api")                    # la sección Referencias va después de los repos de trabajo
            self.assertIn("INFO|ref:api|API [v1] en su ref", r.stdout)                      # sin ◌: no se vigila
            h = json.loads(cli(lab, "handover.py", "--format", "json").stdout)
            c = next(x for x in h["components"] if x["alias"] == "API")
            self.assertEqual((c["mode"], c["ref"], c["watch"]), ("reference", "v1", False))
            md = cli(lab, "handover.py", "--format", "md").stdout
            self.assertIn("referencia (v1)", md)

    def test_el_check_agregado_resume_las_referencias(self):
        with TC.CLab() as lab:
            cli(lab, "components.py", "edit", "--alias", "api", "--mode", "reference", "--ref", "v1")
            r = subprocess.run([sys.executable, "-I", os.path.join(E.SCRIPTS, "checks", "all.py"), "--home", lab.arkana, "--component", "api"], capture_output=True, text=True,
                               env=lab.env, stdin=subprocess.DEVNULL, timeout=120)
            self.assertIn("INFO|referencias|1 componentes de referencia", r.stdout)


if __name__ == "__main__":
    unittest.main()
