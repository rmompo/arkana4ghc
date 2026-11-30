"""stream.py: lectura del JSONL del worker de Copilot (turnos, denegaciones, créditos, informe)."""
import json
import unittest

import common  # noqa: F401
import stream


def ev(t, data=None, **extra):
    return json.dumps(dict({"type": t, "data": data or {}}, **extra))


class TestRun(unittest.TestCase):
    def test_flujo_completo(self):
        r = stream.Run()
        for l in (ev("session.start"), ev("assistant.turn_start"),
                  ev("tool.execution_start", {"toolCallId": "a", "toolName": "edit", "arguments": {"path": "/r/AGENTS.md", "new_str": "- nota"}}),
                  ev("tool.execution_complete", {"toolCallId": "a", "success": False, "result": {"message": "Permission denied", "code": "denied"}}),
                  ev("tool.execution_start", {"toolCallId": "b", "toolName": "view", "arguments": {"path": "/r/x"}}),
                  ev("tool.execution_complete", {"toolCallId": "b", "success": True, "result": {"content": "x"}}),
                  ev("assistant.message", {"content": "pienso", "toolRequests": [{"x": 1}], "model": "m1"}),
                  ev("assistant.turn_start"),
                  ev("assistant.message", {"content": "Listo\n```json\n{\"estado\": \"hecha\"}\n```", "toolRequests": []}),
                  ev("session.usage_checkpoint", {"totalNanoAiu": 1.5e9}),
                  ev("result", {}, sessionId="S1", exitCode=0), "no es json", "[1]"):
            r.feed(l)
        d = r.resultado()
        self.assertEqual((d["turnos"], d["herramientas"], d["creditos"], d["session_id"], d["exit_code"], d["modelo"]), (2, 2, 1.5, "S1", 0, "m1"))
        self.assertEqual(d["denegaciones"], [{"herramienta": "edit", "ruta": "/r/AGENTS.md", "texto": "- nota", "motivo": "Permission denied"}])
        self.assertEqual(d["informe"], {"estado": "hecha"})
        self.assertEqual(d["eventos"], 11)

    def test_sin_coste_no_se_estima_y_un_fallo_que_no_es_denegacion_no_cuenta(self):
        r = stream.Run()
        r.feed(ev("tool.execution_complete", {"toolCallId": "z", "success": False, "result": {"message": "boom", "code": "failed"}}))
        self.assertIsNone(r.creditos)
        self.assertEqual(r.denegaciones, [])


class TestExtractReport(unittest.TestCase):
    def test_ultimo_bloque_gana_y_hay_alternativas(self):
        self.assertEqual(stream.extract_report('```json\n{"a": 1}\n```\ny luego\n```json\n{"a": 2}\n```'), {"a": 2})
        self.assertEqual(stream.extract_report('{"a": 3}'), {"a": 3})
        self.assertEqual(stream.extract_report('Aquí va: {"a": 4} fin'), {"a": 4})

    def test_basura_da_none(self):
        for t in ("", None, "sin json", "```json\n[1]\n```", "{roto"):
            self.assertIsNone(stream.extract_report(t), t)


if __name__ == "__main__":
    unittest.main()
