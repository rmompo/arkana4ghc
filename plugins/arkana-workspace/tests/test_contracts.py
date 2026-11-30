"""Cada plugin de Arkana lleva un arkana-plugin.json válido y el marketplace no lista plugins que ya no existen."""
from pathlib import Path
import json
import os
import sys
import unittest

import environment as E

sys.path.insert(0, os.path.join(E.SCRIPTS, "_core"))
from arkana_core import contract  # noqa: E402

PLUGINS = os.path.abspath(os.path.join(E.PLUGIN, ".."))


class TestContratos(unittest.TestCase):
    def test_contratos_validos(self):
        # `arkana` (el instalador) no es un plugin gestionado: no tiene contrato y su nombre no cumple `arkana-<nombre>`
        nombres = [d for d in sorted(os.listdir(PLUGINS)) if d.startswith("arkana-") and os.path.isfile(os.path.join(PLUGINS, d, ".github", "plugin", "plugin.json"))]
        self.assertIn("arkana-workspace", nombres)
        for d in nombres:
            self.assertEqual(contract.load(os.path.join(PLUGINS, d))["plugin"], d)

    def test_el_marketplace_solo_lista_plugins_que_existen(self):
        mk = json.loads(Path(os.path.join(PLUGINS, "..", ".github", "plugin", "marketplace.json")).read_text())
        for p in mk["plugins"]:
            self.assertTrue(os.path.isdir(os.path.join(PLUGINS, "..", p["source"])), p["name"])
        self.assertNotIn("arkana-env", [p["name"] for p in mk["plugins"]])

    def test_el_codigo_copiado_del_nucleo_esta_al_dia(self):
        import subprocess
        r = subprocess.run(["bash", os.path.join(PLUGINS, "..", "scripts", "vendor-core.sh"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
