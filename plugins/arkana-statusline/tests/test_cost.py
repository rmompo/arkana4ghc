"""La statusline es la ÚNICA escritora del coste real de la sesión (créditos de IA); funciona dentro y fuera de un workspace y en menos de 300 ms."""
from pathlib import Path
import json
import os
import stat
import subprocess
import sys
import time
import unittest

import lab as L
import statusline as S


class TestCoste(unittest.TestCase):
    def fichero(self, lab, sid="sess-1"):
        return os.path.join(lab.arkana, ".arkana", "arkana-statusline", "state", "sessions", sid + ".json")

    def test_escribe_el_ultimo_coste_con_modo_600_y_solo_si_cambia(self):
        with L.Lab() as lab:
            self.assertEqual(lab.run("app", {"ai_used": {"total_nano_aiu": 0}}).returncode, 0)
            self.assertFalse(os.path.exists(self.fichero(lab)))                                  # coste 0: nada
            lab.run("app", {"ai_used": {"total_nano_aiu": 2500000000}})
            f = self.fichero(lab)
            d = json.loads(Path(f).read_text())
            self.assertEqual((d["session_id"], d["cost_credits"]), ("sess-1", 2.5))
            self.assertEqual(stat.S_IMODE(os.stat(f).st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(f)).st_mode), 0o700)
            os.utime(f, (1, 1))
            lab.run("app", {"ai_used": {"total_nano_aiu": 2500000000}})
            self.assertEqual(os.path.getmtime(f), 1)                                             # mismo valor: no se reescribe
            lab.run("app", {"ai_used": {"total_nano_aiu": 7250000000}})
            self.assertEqual(json.loads(Path(f).read_text())["cost_credits"], 7.25)                               # se reescribe con el último
            lab.run("app", {"ai_used": {"total_nano_aiu": 1000000000}, "session_id": "sess-2"})
            lab.run("app", {"ai_used": {"total_nano_aiu": 3000000000}, "session_id": "../mala"})
            self.assertEqual(sorted(os.listdir(os.path.dirname(f))), ["sess-1.json", "sess-2.json"])      # ids con caracteres raros, nunca
            self.assertFalse([x for x in os.listdir(os.path.dirname(f)) if x.endswith(".tmp")])

    def test_el_fichero_guarda_creditos_nunca_dolares_y_sin_dato_no_escribe(self):
        with L.Lab() as lab:
            lab.run("app", {"ai_used": {"total_nano_aiu": 4_200_000_000}, "session_id": "sess-9"})
            d = json.loads(Path(self.fichero(lab, "sess-9")).read_text())
            self.assertEqual(d["cost_credits"], 4.2)
            self.assertNotIn("cost_usd", d)
            r = lab.run("app", {"ai_used": None, "session_id": "sess-8"})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse(os.path.exists(self.fichero(lab, "sess-8")))                          # sin dato (null): nada, nunca 0
            self.assertIn("S–", S.plain(r.stdout))

    def test_fuera_de_un_workspace_funciona_y_no_escribe_nada(self):
        with L.Lab() as lab:
            fuera = os.path.join(lab.root, "suelto")
            os.makedirs(fuera)
            subprocess.run(["git", "init", "-q", "-b", "main", fuera], check=True, env=L.GITENV)
            env = {k: v for k, v in lab.env.items() if k != "ARKANA_HOME"}
            r = subprocess.run([sys.executable, "-I", os.path.join(L.SL, "statusline.py")], input=json.dumps({"workspace": {"current_dir": fuera}, "model": {"display_name": "M"},
                               "ai_used": {"total_nano_aiu": 1000000000}, "session_id": "s"}), capture_output=True, text=True, env=dict(env, COLUMNS="100"), cwd=lab.root)
            self.assertEqual(r.returncode, 0, r.stderr)
            lineas = S.plain(r.stdout).splitlines()
            self.assertEqual(len(lineas), 1)                                       # una sola pieza: va con el plan y los costes
            self.assertIn("suelto@main:", lineas[0]); self.assertIn("main", lineas[0])
            self.assertIn("P0.00 S1.00", lineas[0])
            self.assertFalse(os.path.exists(self.fichero(lab, "s")))

    def test_la_marca_de_evolve_sale_solo_si_el_layout_del_repo_es_anterior_al_que_conoce_la_version(self):
        from arkana_core import project
        with L.Lab() as lab:
            self.assertIn("REQUIRED /arkana-evolve:apply", S.plain(lab.run("arkana", columns=200).stdout))      # sin arkana-project.json: layout 0
            L.wj(project.path(lab.arkana), {"layout": project.LAYOUT_KNOWN - 1})
            self.assertIn("REQUIRED /arkana-evolve:apply", S.plain(lab.run("api", columns=200).stdout))
            L.wj(project.path(lab.arkana), {"layout": project.LAYOUT_KNOWN})
            self.assertNotIn("REQUIRED", lab.run("arkana", columns=200).stdout)                               # al día: ninguna marca
            L.wj(project.path(lab.arkana), {"layout": project.LAYOUT_KNOWN + 1})
            self.assertNotIn("REQUIRED", lab.run("arkana", columns=200).stdout)                               # por delante: es otro aviso (actualizar el plugin)

    def test_entrada_basura_y_workspace_sin_repos_nunca_rompen(self):
        with L.Lab() as lab:
            for entrada in ("", "{no json", "[]", "{}"):
                r = subprocess.run([sys.executable, "-I", os.path.join(L.SL, "statusline.py")], input=entrada, capture_output=True, text=True, env=dict(lab.env, COLUMNS="80"), cwd=lab.root)
                self.assertEqual(r.returncode, 0, entrada)
                self.assertTrue(r.stdout.strip(), entrada)

    def test_la_actual_sale_en_naranja_brillante_y_los_docs_no_salen(self):
        with L.Lab() as lab:
            r = lab.run("api", columns=200)
            self.assertIn("\033[1;38;5;214mAPI\033[0m\033[31m@\033[0m", r.stdout)
            self.assertIn("\033[38;5;208mAPP\033[0m\033[31m@\033[0m", r.stdout)
            self.assertNotIn("DOCS", S.plain(r.stdout))                                          # tipo docs sin `statusline: true`: oculto

    def test_menos_de_300_ms_con_siete_componentes(self):
        with L.Lab() as lab:
            lab.run("app")                                                                      # calienta cachés
            tiempos = []                                                                        # el mejor de varios: la carga de la máquina no debe dar falsos fallos
            for _ in range(5):
                t = time.time()
                self.assertEqual(lab.run("app").returncode, 0)
                tiempos.append(time.time() - t)
            self.assertLess(min(tiempos), 0.3, tiempos)


if __name__ == "__main__":
    unittest.main()
