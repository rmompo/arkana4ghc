"""checks/tools.py y checks/vpn.py (antes arkana-env y arkana-vpn) y component.py: sin red real ni DNS."""
from pathlib import Path
import json
import os
import subprocess
import sys
import unittest

import environment as E
import test_credentials as TC
import test_layout as TL

sys.path.insert(0, os.path.join(E.SCRIPTS, "lib"))
sys.path.insert(0, os.path.join(E.SCRIPTS, "checks"))
import proc  # noqa: E402
import vpn  # noqa: E402

CK = os.path.join(E.SCRIPTS, "checks")


def run(lab, script, *a):
    return subprocess.run([sys.executable, "-I", os.path.join(CK, script), *a, "--home", lab.arkana], capture_output=True, text=True,
                          env={k: v for k, v in dict(lab.env, HOME=lab.home_dir).items() if k not in ("NVM_DIR", "ARKANA_NODE")}, timeout=60, stdin=subprocess.DEVNULL)


def estados(r):
    return {l.split("|")[1]: l.split("|")[0] for l in r.stdout.splitlines() if l.count("|") >= 2 and l.split("|")[0] in ("OK", "WARN", "FAIL", "INFO")}


class TestProc(unittest.TestCase):
    def test_timeout_mata_tambien_a_los_nietos(self):
        rc, _ = proc.run(["bash", "-c", "sleep 30 & sleep 30; :"], timeout=1)
        self.assertEqual(rc, 124)

    def test_salida_y_codigo(self):
        self.assertEqual(proc.run(["bash", "-c", "echo hola; exit 3"]), (3, "hola"))
        self.assertEqual(proc.run(["no-existe-xyz"])[0], 127)


class TestTools(unittest.TestCase):
    def declarar(self, lab, tools=None, **extra):
        p = lab.arkana + "/.arkana/arkana-workspace/tools.json"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        Path(p).write_text(json.dumps(dict({"schema_version": 1, "tools": tools or []}, **extra)))

    def herramienta_falsa(self, lab, nombre="faketool", version="4.5.6"):
        d = os.path.join(lab.root, nombre)
        os.makedirs(os.path.join(d, "bin"))
        with open(os.path.join(d, "bin", nombre), "w") as f:
            f.write(f"#!/bin/sh\necho '{nombre} {version}'\n")
        os.chmod(os.path.join(d, "bin", nombre), 0o755)
        return d

    def configurar_jira(self, lab):
        f = os.path.join(lab.arkana, ".arkana", "core", "workspace.json")
        d = json.loads(Path(f).read_text())
        d["jira"] = {"url": "https://jira.example", "token_ref": "JIRA_TOKEN"}
        Path(f).write_text(json.dumps(d))

    def test_sin_checks_de_jira_ni_de_claude(self):
        with TC.CLab() as lab:
            self.configurar_jira(lab)
            e = estados(run(lab, "tools.py", "--no-network"))
            self.assertEqual([k for k in e if k.startswith("jira") or "claude" in k], [])           # Jira queda fuera de alcance (D-02)

    def test_copilot_cli_version_minima(self):
        with TC.CLab() as lab:
            falso = os.path.join(lab.root, "bin-copilot"); os.makedirs(falso)
            for v, esperado in (("1.0.117", "OK"), ("1.0.99", "FAIL")):
                with open(os.path.join(falso, "copilot"), "w") as f:
                    f.write(f"#!/bin/sh\necho 'GitHub Copilot CLI {v}.'\n")
                os.chmod(os.path.join(falso, "copilot"), 0o755)
                r = subprocess.run([sys.executable, "-I", os.path.join(CK, "tools.py"), "--no-network", "--home", lab.arkana], capture_output=True, text=True,
                                   env=dict(lab.env, PATH=falso + os.pathsep + lab.env["PATH"]), stdin=subprocess.DEVNULL, timeout=60)
                self.assertEqual(estados(r)["copilot-cli"], esperado, v)
            vacio = os.path.join(lab.root, "vacio"); os.makedirs(vacio)
            r = subprocess.run([sys.executable, "-I", os.path.join(CK, "tools.py"), "--no-network", "--home", lab.arkana], capture_output=True, text=True,
                               env=dict(lab.env, PATH=vacio), stdin=subprocess.DEVNULL, timeout=60)
            self.assertEqual(estados(r)["copilot-cli"], "FAIL")                                      # sin copilot en el PATH

    def test_entorno_vacio_marca_lo_que_falta_y_no_muestra_secretos(self):
        with TC.CLab() as lab:
            TC.C.set_key(lab.arkana, "GIT_TOKEN_BE", TC.SECRETO)
            r = run(lab, "tools.py", "--no-network")
            e = estados(r)
            self.assertEqual(e["herramientas"], "INFO")                 # nada declarado: no se exige ninguna herramienta del stack
            self.assertEqual([k for k in e if k.startswith(("nvm", "node-nvmrc", "symlink-", "puerto-", "registro-"))], [])       # no hay nada del stack fijado en el código
            self.assertEqual(e["cred-host.example"], "OK")              # por token_ref en .credentials
            self.assertNotIn("S3CRETO", r.stdout + r.stderr)

    def test_comprueba_lo_declarado_version_ausente_y_discrepancia(self):
        with TC.CLab() as lab:
            falsa = self.herramienta_falsa(lab)
            self.declarar(lab, [{"tool": "faketool", "version": "4.5", "path": falsa}, {"tool": "otra", "version": "9", "path": self.herramienta_falsa(lab, "otra", "1.2.3")},
                                {"tool": "no-existe-xyz", "version": "1"}])
            e = estados(run(lab, "tools.py", "--no-network"))
            self.assertEqual((e["faketool"], e["otra"], e["no-existe-xyz"]), ("OK", "WARN", "FAIL"))   # 4.5 es prefijo de 4.5.6; 9 ≠ 1.2.3; la tercera no existe
            self.assertNotIn("herramientas", e)

    def test_versiones_de_los_componentes_y_prefijo_de_version(self):
        with TC.CLab() as lab:
            falsa = self.herramienta_falsa(lab, "jq", "1.7.1")
            self.declarar(lab, [{"tool": "jq", "path": falsa, "version": "1.7"}])
            r = run(lab, "tools.py", "--no-network")
            self.assertIn("OK|jq|", r.stdout)

    def test_registros_y_paquetes_declarados(self):
        with TC.CLab() as lab:
            falsa = self.herramienta_falsa(lab)
            self.declarar(lab, [{"tool": "faketool", "version": "4", "path": falsa, "packages": ["@acme/cli@1.0"],
                                 "registries": {"@acme": "https://reg.example/npm/", "@falta": "https://otro.example/", "@dist": "https://a.example/"}}])
            with open(os.path.join(lab.home_dir, ".npmrc"), "w") as f:
                f.write("@acme:registry=https://reg.example/npm\n@dist:registry=https://b.example/\n")
            e = estados(run(lab, "tools.py", "--no-network"))
            self.assertEqual((e["registro-@acme"], e["registro-@falta"], e["registro-@dist"]), ("OK", "FAIL", "WARN"))   # coincide (sin barra final); ausente; otro distinto
            self.assertEqual(e["faketool-paquete-@acme/cli"], "INFO")                                                 # solo se saben comprobar los paquetes globales de node

    def test_urls_y_puertos_solo_los_declarados(self):
        import socket
        with TC.CLab() as lab:
            srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
            ocupado = srv.getsockname()[1]
            try:
                self.declarar(lab, [], ports=[ocupado], urls=["https://no-resuelve.invalid"])
                e = estados(run(lab, "tools.py", "--no-network"))
                self.assertEqual(e[f"puerto-{ocupado}"], "WARN")                                # ocupado
                self.assertNotIn("red-no-resuelve.invalid", e)                                   # --no-network: no se contacta con la URL
            finally:
                srv.close()

    def test_sin_workspace_sale_con_3(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(CK, "tools.py"), "--home", "/no/existe"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 3)


class TestVpn(unittest.TestCase):
    def test_clasificacion_de_errores(self):
        for texto, cls in (("fatal: Could not resolve host: x", "red"), ("remote: HTTP Basic: Access denied", "cred"),
                           ("error: 403 forbidden", "perm"), ("fatal: repository 'x' not found", "noexiste"), ("otra cosa", "otro")):
            self.assertEqual(vpn.classify(texto), cls, texto)

    def test_host_y_url_limpia(self):
        self.assertEqual(vpn.host_of("https://u:p@h.example:8443/g/r.git"), "h.example")
        self.assertEqual(vpn.host_of("git@h.example:g/r.git"), "h.example")
        self.assertEqual(vpn.clean_url("https://u:S3CRETO@h/g"), "https://h/g")
        self.assertEqual(vpn.host_of("/tmp/local/origin.git"), "")

    def test_remoto_local_lectura_y_escritura_y_remoto_con_host_omitido(self):
        with TC.CLab() as lab:
            bare = os.path.join(lab.root, "origin.git")
            subprocess.run(["git", "init", "-q", "--bare", bare], check=True)
            repo = lab.ws + "/api"
            env = dict(os.environ, GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")
            subprocess.run(["git", "-C", repo, "remote", "set-url", "origin", bare], check=True)
            subprocess.run(["git", "-C", repo, "commit", "-q", "--allow-empty", "-m", "i"], check=True, env=env)
            r = run(lab, "vpn.py", "--component", "api", "--no-network")
            self.assertIn("lectura OK · escritura OK", r.stdout)
            self.assertIn("WARN|repo-api|", r.stdout); self.assertIn("no existe en el remoto", r.stdout)       # el remoto está vacío: aún no hay rama
            self.assertNotIn("S3CRETO", r.stdout)
            r = run(lab, "vpn.py", "--component", "arkana", "--no-network")           # remoto con host: no se contacta
            self.assertIn("INFO|repo-arkana|", r.stdout); self.assertIn("omitido", r.stdout)


class TestReferencia(unittest.TestCase):
    """Componente `mode: reference`: una dependencia fijada a un tag (HEAD separado) con el árbol modificado por su propio tooling."""
    GIT = dict(os.environ, GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")

    def git(self, repo, *a):
        return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, check=True, env=self.GIT)

    def con_registro(self, lab):
        """El proyecto ya migrado: registro compartido con el id de cada pieza y los mismos ids en el manifiesto local."""
        f = os.path.join(lab.arkana, ".arkana", "core", "workspace.json")
        d = json.loads(Path(f).read_text())
        ids = {}
        for n, b in enumerate([d["arkana"]] + d["components"], 1):
            b["id"] = ids[b.get("alias", "ARKANA").lower()] = "%08d-0000-4000-8000-000000000000" % n
        Path(f).write_text(json.dumps(d))
        Path(lab.arkana, "arkana-project.json").write_text(json.dumps({"schema_version": 1, "layout": 5, "workspace": {"id": "x", "name": "t"},
                                                                       "components": [{"id": i, "alias": a} for a, i in ids.items()]}))

    def preparar(self, lab, *opciones, alias="api"):
        repo = os.path.join(lab.ws, alias)
        if not os.path.isdir(os.path.join(repo, ".git")):
            os.makedirs(repo, exist_ok=True)
            subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
        self.con_registro(lab)
        self.git(repo, "commit", "-q", "--allow-empty", "-m", "i")
        self.git(repo, "tag", "v6.2.0")
        Path(repo, "angular.json").write_text("{}\n")
        self.git(repo, "add", "angular.json")
        self.git(repo, "commit", "-q", "-m", "otro")
        self.git(repo, "checkout", "-q", "--detach", "v6.2.0")                      # lo correcto para una dependencia: HEAD separado en el tag
        Path(repo, "angular.json").write_text('{"baseHref": "/x/"}\n')              # el tooling del repo lo reescribe cada vez
        r = subprocess.run([sys.executable, "-I", os.path.join(E.SCRIPTS, "lib", "components.py"), "edit", "--alias", alias, *opciones, "--home", lab.arkana],
                           capture_output=True, text=True, env=lab.env, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, r.stdout
        return repo

    def check(self, lab, alias="api"):
        return run(lab, "component.py", "--component", alias, "--no-network")

    def test_en_su_ref_y_con_el_arbol_modificado_da_cero_fallos_y_cero_avisos(self):
        with TC.CLab() as lab:
            self.preparar(lab, "--mode", "reference", "--ref", "v6.2.0")
            r = self.check(lab)
            e = estados(r)
            self.assertIn("RESUMEN|0 FAIL|0 WARN", r.stdout, r.stdout)
            self.assertEqual(e["ref"], "OK")
            self.assertEqual(e["omitidos"], "INFO")
            for omitido in ("gitignore-env", "ignore-editor", "env-versionado", "env-example", "git-identidad", "gitattributes-eol", "husky-hooks", "commits", "rama"):
                self.assertNotIn(omitido, e)
            self.assertIn("gitignore-env", r.stdout.split("INFO|omitidos|")[1])               # la línea lista lo que no se exige
            for mantenido in ("componente", "arkana-presente", "arkana-escribible", "registro", "permisos"):
                self.assertIn(mantenido, e)

    def test_si_se_mueve_el_head_avisa_con_warn_ref(self):
        with TC.CLab() as lab:
            repo = self.preparar(lab, "--mode", "reference", "--ref", "v6.2.0")
            self.git(repo, "checkout", "-q", "--force", "-B", "main", "HEAD")
            self.git(repo, "commit", "-q", "--allow-empty", "-m", "trabajo local")
            r = self.check(lab)
            self.assertEqual(estados(r)["ref"], "WARN")
            self.assertIn("component edit --mode work", r.stdout)

    def test_sin_ref_declarado_solo_informa_y_con_ref_inexistente_avisa(self):
        with TC.CLab() as lab:
            self.preparar(lab, "--mode", "reference")
            self.assertEqual(estados(self.check(lab))["ref"], "INFO")
        with TC.CLab() as lab:
            self.preparar(lab, "--mode", "reference", "--ref", "v9.9.9")
            r = self.check(lab)
            self.assertEqual(estados(r)["ref"], "WARN")
            self.assertIn("git fetch --tags", r.stdout)

    def test_checks_skip_vacio_ejecuta_todos_y_uno_explicito_sustituye_al_defecto(self):
        with TC.CLab() as lab:
            self.preparar(lab, "--mode", "reference", "--ref", "v6.2.0", "--checks-skip", "commits")
            e = estados(self.check(lab))
            self.assertIn("gitignore-env", e)                                                   # ya no está en el conjunto: se ejecuta
            self.assertNotIn("commits", e)
        with TC.CLab() as lab:
            self.preparar(lab, "--mode", "reference", "--ref", "v6.2.0")
            f = os.path.join(lab.arkana, ".arkana", "core", "workspace.json")
            d = json.loads(Path(f).read_text())
            next(c for c in d["components"] if c["alias"] == "api")["checks_skip"] = []
            Path(f).write_text(json.dumps(d))
            e = estados(self.check(lab))
            self.assertNotIn("omitidos", e)                                                     # presente y vacío manda: se ejecuta todo
            for i in ("gitignore-env", "git-identidad", "commits"):
                self.assertIn(i, e)

    def test_otro_alias_cualquiera_puede_ser_referencia_sin_tocar_codigo(self):
        with TC.CLab() as lab:
            repo = self.preparar(lab, "--mode", "reference", "--ref", "v6.2.0", alias="docs")
            r = self.check(lab, "docs")
            self.assertEqual(estados(r)["ref"], "OK")

    def test_un_componente_de_trabajo_se_comporta_como_siempre(self):
        with TC.CLab() as lab:
            e = estados(self.check(lab))
            for i in ("gitignore-env", "ignore-editor", "env-versionado", "git-identidad", "commits", "rama"):
                self.assertIn(i, e)
            self.assertNotIn("omitidos", e)
            self.assertNotIn("ref", e)


class TestComponent(unittest.TestCase):
    def test_componente_sin_git_y_guardia_de_permisos(self):
        with TC.CLab() as lab:
            r = run(lab, "component.py", "--component", "docs", "--no-network")
            e = estados(r)
            self.assertEqual(e["permisos"], "OK"); self.assertEqual(e["commits"], "OK"); self.assertNotIn("claude-md", e); self.assertEqual(e["git-repo"], "WARN")
            self.assertEqual(r.returncode, 0)
            os.makedirs(os.path.join(lab.home_dir, ".copilot"), exist_ok=True)
            with open(os.path.join(lab.home_dir, ".copilot", "settings.json"), "w") as f:
                json.dump({"disableAllHooks": True}, f)
            r = run(lab, "component.py", "--component", "docs", "--no-network")
            self.assertEqual(estados(r)["permisos"], "FAIL")                          # sin hooks no hay guardia
            self.assertEqual(r.returncode, 1)

    def test_politica_versioned_env_baja_los_fallos_del_env_a_info(self):
        with TC.CLab() as lab:
            repo = lab.ws + "/api"
            env = dict(os.environ, GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")
            Path(repo, ".env").write_text("K=v\n")
            subprocess.run(["git", "-C", repo, "add", "-f", ".env"], check=True)
            subprocess.run(["git", "-C", repo, "commit", "-q", "-m", "i"], check=True, env=env)
            e = estados(run(lab, "component.py", "--component", "api", "--no-network"))
            self.assertEqual((e["env-versionado"], e["env-historial"]), ("FAIL", "FAIL"))
            Path(lab.arkana, "arkana-project.json").write_text(json.dumps({"schema_version": 1, "layout": 3, "workspace": {"id": "x", "name": "w"}, "components": []}))
            cfg = lambda *a: subprocess.run([sys.executable, "-I", os.path.join(E.SCRIPTS, "lib", "config.py"), "policy", *a, "--home", lab.arkana],
                                            capture_output=True, text=True, env=lab.env, stdin=subprocess.DEVNULL)
            self.assertEqual(cfg("--key", "versioned_env", "--value", "true").returncode, 0)
            e = estados(run(lab, "component.py", "--component", "api", "--no-network"))
            self.assertEqual((e["env-versionado"], e["env-historial"]), ("INFO", "INFO"))
            self.assertEqual(cfg("--key", "otra", "--value", "true").returncode, 1)
            self.assertEqual(cfg("--key", "versioned_env", "--value", "quizas").returncode, 1)
            self.assertIn("true", cfg().stdout)

    def test_se_deduce_del_directorio_actual(self):
        with TC.CLab() as lab:
            r = subprocess.run([sys.executable, "-I", os.path.join(CK, "component.py"), "--home", lab.arkana, "--no-network"], capture_output=True, text=True,
                               cwd=lab.ws + "/api", env=lab.env, stdin=subprocess.DEVNULL)
            self.assertIn("api", r.stdout.splitlines()[0])
            r = subprocess.run([sys.executable, "-I", os.path.join(CK, "component.py"), "--home", lab.arkana], capture_output=True, text=True, cwd="/", env=lab.env, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 3)


if __name__ == "__main__":
    unittest.main()
