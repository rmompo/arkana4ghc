"""install / check / fix de arkana-messaging: almacén, plugin habilitado y latido; todo con HOME y COPILOT_HOME falsos, un `copilot` falso y sin escribir nada en los repos."""
import os
import shutil
import subprocess
import unittest

import lab as L
from lab import Lab


def ops(lab, who, *a, env=None):
    return subprocess.run(["bash", L.CLI, *a], capture_output=True, text=True, env=dict(lab.env, **(env or {})), cwd=lab.cwd(who), timeout=60,
                          stdin=subprocess.DEVNULL)


def instrucciones(lab):
    """Ficheros de instrucciones que habría en las carpetas de las piezas."""
    return [f for who in ("arkana", "app", "api", "app-web") for f in ("CLAUDE.md", "CLAUDE.local.md", "ARKANA.local.md", "AGENTS.md", ".github/copilot-instructions.md")
            if os.path.exists(os.path.join(lab.cwd(who), f))]


def fake_copilot(lab, code=0):
    """`copilot` falso en el PATH que anota sus argumentos; devuelve (env, fichero de registro)."""
    bindir = os.path.join(lab.root, "bin")
    os.makedirs(bindir, exist_ok=True)
    log = os.path.join(lab.root, "copilot.log")
    with open(os.path.join(bindir, "copilot"), "w") as f:
        f.write(f'#!/bin/sh\necho "$@" >> "{log}"\n[ {code} -eq 0 ] || echo "boom" >&2\nexit {code}\n')
    os.chmod(os.path.join(bindir, "copilot"), 0o755)
    return {"PATH": bindir + os.pathsep + os.environ["PATH"]}, log


def settings(lab, obj):
    os.makedirs(os.path.join(lab.home, ".copilot"), exist_ok=True)
    lab.jdump(os.path.join(lab.home, ".copilot", "settings.json"), obj)


class TestOps(unittest.TestCase):
    def test_check_avisa_install_crea_el_almacen_y_no_escribe_nada_en_los_repos(self):
        with Lab() as lab:
            r = ops(lab, "app", "check")
            self.assertIn("WARN|almacen", r.stdout)
            self.assertIn("WARN|latido", r.stdout)
            self.assertIn("INFO|plugin", r.stdout)                                                              # sin ajustes de usuario: no se asume nada
            self.assertNotIn("semilla", r.stdout)
            self.assertEqual(ops(lab, "app", "install", "--dry-run").returncode, 0)
            self.assertFalse(os.path.isdir(lab.store("messages")))                                              # dry-run no escribe
            r = ops(lab, "app", "install")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertTrue(os.path.isdir(lab.store("messages")))
            self.assertFalse(os.path.exists(os.path.join(lab.home, ".copilot", "settings.json")))               # los ajustes no se tocan a mano
            self.assertEqual(instrucciones(lab), [])                                                            # nada en los repos
            r = ops(lab, "app", "check", "--all")
            self.assertIn("WARN|latido", r.stdout)                                                             # aún no han corrido hooks
            r = ops(lab, "app", "fix").stdout
            self.assertIn("WARN|latido", r)                                                                    # fix no arregla el latido, pero lo sigue avisando
            self.assertIn("sin arreglo automático", r)
            self.assertNotIn("nada que hacer", r)

    def test_plugin_deshabilitado_se_avisa_y_install_ejecuta_copilot_plugin_enable(self):
        with Lab() as lab:
            env, log = fake_copilot(lab)
            settings(lab, {"enabledPlugins": {"arkana-messaging@arkana": False}})
            self.assertIn("WARN|plugin", ops(lab, "app", "check").stdout)
            self.assertIn("DRY|plugin", ops(lab, "app", "install", "--dry-run", env=env).stdout)
            self.assertFalse(os.path.exists(log))
            r = ops(lab, "app", "install", env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("OK|plugin", r.stdout)
            with open(log) as f:
                self.assertIn("plugin enable arkana-messaging@arkana", f.read())
            os.remove(log)
            self.assertEqual(ops(lab, "app", "install", "--no-settings", env=env).returncode, 0)
            self.assertFalse(os.path.exists(log))
            settings(lab, {"enabledPlugins": {"arkana-messaging@arkana": True}})
            self.assertIn("OK|plugin", ops(lab, "app", "check").stdout)

    def test_si_copilot_falla_al_habilitar_avisa_con_el_comando(self):
        with Lab() as lab:
            env, _ = fake_copilot(lab, code=1)
            settings(lab, {"enabledPlugins": {"arkana-messaging@arkana": False}})
            r = ops(lab, "app", "install", env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("WARN|plugin|no se pudo habilitar", r.stdout)
            self.assertIn("copilot plugin enable arkana-messaging@arkana", r.stdout)

    def test_latido_reciente_del_componente(self):
        with Lab() as lab:
            ops(lab, "app", "install")
            sess = os.path.join(lab.store("sessions")); os.makedirs(sess)
            lab.jdump(os.path.join(sess, "otra.json"), {"actor": "app", "event": "stop"})
            self.assertIn("OK|latido|hay un latido reciente", ops(lab, "app", "check").stdout)
            self.assertIn("WARN|latido", ops(lab, "api", "check").stdout)                                      # el latido es de otro componente
            os.utime(os.path.join(sess, "otra.json"), (1, 1))
            self.assertIn("WARN|latido", ops(lab, "app", "check").stdout)                                      # demasiado viejo

    def test_fix_repone_el_almacen_y_solo_eso(self):
        with Lab() as lab:
            ops(lab, "app", "install")
            shutil.rmtree(lab.store("messages"))
            self.assertIn("WARN|almacen", ops(lab, "app", "check").stdout)
            r = ops(lab, "app", "fix")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("OK|almacen|almacén creado", r.stdout)
            self.assertTrue(os.path.isdir(lab.store("messages")))
            self.assertNotIn("plugin|", r.stdout)                                                           # el plugin no figura en los ajustes: fix no lo toca

    def test_sin_componente_es_precondicion(self):
        with Lab() as lab:
            self.assertEqual(ops(lab, "fuera", "check").returncode, 3)


if __name__ == "__main__":
    unittest.main()
