"""Migración 0011: las referencias de tareas y notas pasan a AT-NNN y AN-NNN."""
import json
import unittest

from test_evolve import Lab


def escribir(lab, tareas=None, notas=None):
    if tareas is not None:
        lab.write(".arkana/arkana-todo/todos.json", {"version": 1, "next": 40, "tareas": tareas})
    if notas is not None:
        lab.write(".arkana/arkana-note/notes.json", {"version": 1, "next": 12, "notas": notas})


def leer(lab, ruta):
    return json.loads(lab.read(ruta))


def t(i, **kw):
    return dict({"id": i, "titulo": "x" + i, "estado": "pending", "prioridad": "medium", "vence": "", "componente": ["*"], "creada": "2026-01-01", "cerrada": "", "notas": "n"}, **kw)


def n(i, **kw):
    return dict({"id": i, "titulo": "n" + i, "texto": "", "estado": "active", "componente": ["*"], "creada": "2026-01-01", "modificada": "2026-01-01"}, **kw)


class TestMigracion0011(unittest.TestCase):
    def test_renombra_los_ids_de_tareas_y_notas_sin_tocar_nada_mas(self):
        with Lab() as lab:
            lab.run("apply", "--to", "10")
            escribir(lab, tareas=[t("t-001"), t("t-014"), t("T-020"), t("AT-030")], notas=[n("n-001"), n("n-023"), n("AN-005")])
            self.assertIn("0011", lab.run("check").stdout)
            r = lab.run("apply")
            self.assertEqual(r.returncode, 0, r.stdout)
            tareas = leer(lab, ".arkana/arkana-todo/todos.json")
            notas = leer(lab, ".arkana/arkana-note/notes.json")
            self.assertEqual([x["id"] for x in tareas["tareas"]], ["AT-001", "AT-014", "AT-020", "AT-030"])
            self.assertEqual([x["id"] for x in notas["notas"]], ["AN-001", "AN-023", "AN-005"])
            self.assertEqual((tareas["next"], notas["next"], tareas["tareas"][0]["notas"], notas["notas"][1]["titulo"]), (40, 12, "n", "nn-023"))
            self.assertEqual(lab.project()["layout"], 11)

    def test_conserva_los_numeros_de_mas_de_tres_cifras(self):
        with Lab() as lab:
            lab.run("apply", "--to", "10")
            escribir(lab, tareas=[t("t-1234"), t("t-7")], notas=[n("n-1000")])
            lab.run("apply")
            self.assertEqual([x["id"] for x in leer(lab, ".arkana/arkana-todo/todos.json")["tareas"]], ["AT-1234", "AT-007"])
            self.assertEqual(leer(lab, ".arkana/arkana-note/notes.json")["notas"][0]["id"], "AN-1000")

    def test_idempotente_y_dry_run_no_escribe(self):
        with Lab() as lab:
            lab.run("apply", "--to", "10")
            escribir(lab, tareas=[t("t-001")], notas=[n("n-001")])
            antes = (lab.read(".arkana/arkana-todo/todos.json"), lab.read(".arkana/arkana-note/notes.json"))
            r = lab.run("apply", "--dry-run")
            self.assertIn("DRY|0011:tareas|1 tareas pasan a AT-NNN", r.stdout); self.assertIn("DRY|0011:notas|1 notas pasan a AN-NNN", r.stdout)
            self.assertEqual((lab.read(".arkana/arkana-todo/todos.json"), lab.read(".arkana/arkana-note/notes.json")), antes)
            lab.run("apply")
            despues = (lab.read(".arkana/arkana-todo/todos.json"), lab.read(".arkana/arkana-note/notes.json"))
            self.assertIn("nada que hacer", lab.run("apply").stdout)
            self.assertEqual((lab.read(".arkana/arkana-todo/todos.json"), lab.read(".arkana/arkana-note/notes.json")), despues)

    def test_solo_uno_de_los_almacenes_o_ninguno(self):
        with Lab() as lab:
            lab.run("apply", "--to", "10")
            escribir(lab, notas=[n("n-002")])                                           # sin todos.json
            self.assertEqual(lab.run("apply").returncode, 0)
            self.assertEqual(leer(lab, ".arkana/arkana-note/notes.json")["notas"][0]["id"], "AN-002")
        with Lab() as lab:
            self.assertNotIn("0011:", lab.run("apply").stdout)                          # nada que migrar: solo se estampa
            self.assertEqual(lab.project()["layout"], 11)

    def test_encadena_con_las_migraciones_anteriores_en_una_pasada(self):
        with Lab() as lab:
            lab.run("apply", "--to", "5")
            escribir(lab, tareas=[t("t-001", estado="open", prioridad="normal", componente="all")], notas=[n("n-001", componente="*")])
            self.assertEqual(lab.run("apply").returncode, 0)
            x = leer(lab, ".arkana/arkana-todo/todos.json")["tareas"][0]
            self.assertEqual((x["id"], x["estado"], x["prioridad"], x["componente"]), ("AT-001", "pending", "medium", ["*"]))


if __name__ == "__main__":
    unittest.main()
