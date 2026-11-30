"""Hooks de mensajería (sessionStart, userPromptSubmitted, preCompact, agentStop): solo lectura local, leído/no leído, un solo bloqueo y latido."""
import json
import os
import subprocess
import sys
import unittest

import lab as L
from lab import Lab

HOOKS = os.path.join(L.PLUGIN, "scripts", "hooks.py")


def hook(lab, who, name, ev=None, env=None):
    payload = dict({"sessionId": "s1", "cwd": lab.cwd(who)}, **(ev or {}))
    r = subprocess.run([sys.executable, "-I", HOOKS, name], input=json.dumps(payload), capture_output=True, text=True,
                       env=dict(lab.env, **(env or {})), cwd=lab.cwd(who), timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else None


def ctxt(out):
    return out.get("additionalContext", "") if out else ""


def start(lab, who, sid="s1"):
    """Abre la sesión (inyección completa) y devuelve el contexto."""
    return ctxt(hook(lab, who, "session-start", {"sessionId": sid, "source": "new"}))


class TestHooks(unittest.TestCase):
    def test_session_start_inyecta_lo_nuevo_lo_marca_leido_y_recuerda_lo_abierto(self):
        with Lab() as lab:
            ins, cri = lab.file("i.txt", "Cambia el cliente\n"), lab.file("c.txt", "Compila\n")
            t = lab.put("arkana", "task", "Adaptar el cliente al nuevo contrato", "api", ("--instructions-file", ins, "--criteria-file", cri))
            n = lab.put("app", "notice", "Aviso informativo para el backend", "api")
            out = hook(lab, "api", "session-start", {"source": "new"})
            self.assertEqual(list(out), ["additionalContext"])                                  # salida plana: sin hookSpecificOutput ni systemMessage
            txt = ctxt(out)
            for x in (t, n, "Cambia el cliente", "Compila", "Propón al usuario"):
                self.assertIn(x, txt)
            self.assertIn(t, lab.jload(lab.store("read/api.json"))["ids"])
            # segunda sesión (p. ej. resume): ya leído → solo el recordatorio de lo abierto (la tarea), sin el aviso
            txt2 = start(lab, "api", "s2")
            self.assertIn("Siguen abiertos", txt2)
            self.assertIn(t, txt2)
            self.assertNotIn(n, txt2)
            self.assertNotIn("Cambia el cliente", txt2)                                         # ni el texto completo
            sin = start(lab, "app-web", "s3")                                                   # a app-web no le toca ningún mensaje: solo las instrucciones de uso
            self.assertIn("Mensajería de Arkana", sin)
            self.assertNotIn("Mensajes sin leer", sin)

    def test_las_instrucciones_de_uso_viajan_en_el_hook_y_no_hay_ficheros_en_el_repo(self):
        with Lab() as lab:
            txt = start(lab, "app")
            self.assertIn("/arkana-messaging:get --pending", txt)
            self.assertIn("/arkana-messaging:put --done", txt)
            for x in ("CLAUDE", "Claude"):
                self.assertNotIn(x, txt)
            self.assertEqual(ctxt(hook(lab, "app", "prompt-submit")), "")                       # en cada prompt solo lo nuevo, sin repetir la guía
            for f in ("CLAUDE.md", "CLAUDE.local.md", "ARKANA.local.md", "AGENTS.md"):
                self.assertFalse(os.path.exists(os.path.join(lab.cwd("app"), f)), f)

    def test_primer_prompt_sin_session_start_inyecta_todo_y_despues_solo_lo_nuevo(self):
        with Lab() as lab:                                                                      # sessionStart es perezoso en interactivo
            n = lab.put("api", "notice", "Primer aviso para app", "app")
            txt = ctxt(hook(lab, "app", "prompt-submit", {"prompt": "hola"}))
            self.assertIn("Mensajería de Arkana", txt)
            self.assertIn(n, txt)
            self.assertEqual(ctxt(hook(lab, "app", "prompt-submit")), "")                       # ya leído y con la sesión iniciada
            n2 = lab.put("api", "notice", "Segundo aviso para app", "app")
            txt = ctxt(hook(lab, "app", "prompt-submit"))
            self.assertIn(n2, txt)
            self.assertNotIn(n, txt)
            self.assertNotIn("Mensajería de Arkana", txt)

    def test_pre_compact_hace_que_el_siguiente_prompt_reinyecte_la_guia_y_lo_abierto(self):
        with Lab() as lab:
            ins, cri = lab.file("i.txt", "a\n"), lab.file("c.txt", "b\n")
            t = lab.put("arkana", "task", "Tarea que sigue abierta", "app", ("--instructions-file", ins, "--criteria-file", cri))
            vig = lab.put("arkana", "notice", "Usa siempre commits en inglés", "app", ("--repeat",))
            start(lab, "app")
            self.assertEqual(ctxt(hook(lab, "app", "prompt-submit")), "")
            self.assertIsNone(hook(lab, "app", "pre-compact"))                                  # solo deja la marca
            txt = ctxt(hook(lab, "app", "prompt-submit"))
            for x in ("Mensajería de Arkana", "Siguen abiertos", "Directrices vigentes", t, vig):
                self.assertIn(x, txt)
            self.assertEqual(ctxt(hook(lab, "app", "prompt-submit")), "")                       # la marca se consume una vez

    def test_directrices_vigentes_se_recuerdan_y_las_propuestas_no(self):
        with Lab() as lab:
            vig = lab.put("arkana", "notice", "Usa siempre commits en inglés", "api", ("--repeat",))
            pro = lab.put("app", "notice", "Norma propuesta que aún no rige", "api", ("--repeat",))
            txt = start(lab, "api")
            self.assertIn(vig, txt)
            self.assertNotIn(pro, txt)                                                          # propuesta: no se inyecta ni se recuerda
            txt2 = start(lab, "api", "s2")
            self.assertIn("Directrices vigentes", txt2)                                         # ya leída: se recuerda cada sesión
            self.assertIn(vig, txt2)
            lab.run("arkana", "put", "--activate", pro)
            self.assertIn(pro, ctxt(hook(lab, "api", "prompt-submit", {"sessionId": "s2"})))    # al activarla pasa a ser nueva

    def test_prompt_submit_solo_inyecta_lo_nuevo(self):
        with Lab() as lab:
            start(lab, "app")
            self.assertIsNone(hook(lab, "app", "prompt-submit", {"prompt": "hola"}))
            n = lab.put("api", "notice", "Primer aviso para app", "app")
            out = hook(lab, "app", "prompt-submit")
            self.assertIn(n, ctxt(out))
            self.assertIsNone(hook(lab, "app", "prompt-submit"))                               # ya leído
            n2 = lab.put("api", "notice", "Segundo aviso para app", "app")
            txt = ctxt(hook(lab, "app", "prompt-submit"))
            self.assertIn(n2, txt)
            self.assertNotIn(n, txt)
            start(lab, "api", "s9")
            self.assertIsNone(hook(lab, "api", "prompt-submit", {"sessionId": "s9"}))          # lo que escribe uno no se le inyecta a él

    def test_mensaje_largo_se_da_como_asunto_e_id_y_get_lo_marca_leido(self):
        with Lab() as lab:
            start(lab, "app")
            largo = lab.file("b.txt", "x" * 3000)
            n = lab.put("api", "notice", "Un aviso larguísimo", "app", ("--body-file", largo))
            txt = ctxt(hook(lab, "app", "prompt-submit"))
            self.assertIn(f"get --detail {n}", txt)
            self.assertNotIn("x" * 100, txt)
            self.assertIn(n, ctxt(hook(lab, "app", "prompt-submit")))                          # sigue sin leer: se repite
            self.assertEqual(lab.run("app", "get", "--detail", n).returncode, 0)
            self.assertIsNone(hook(lab, "app", "prompt-submit"))                               # recuperado con get: leído, nada que inyectar

    def test_stop_bloquea_una_vez_solo_ante_alta_prioridad_tarea_o_pregunta(self):
        with Lab() as lab:
            lab.put("api", "notice", "Aviso normal para app", "app")
            self.assertIsNone(hook(lab, "app", "stop"))                                        # un aviso normal no bloquea
            ins, cri = lab.file("i.txt", "a\n"), lab.file("c.txt", "b\n")
            t = lab.put("arkana", "task", "Tarea urgente para app", "app", ("--instructions-file", ins, "--criteria-file", cri, "--priority", "high"))
            self.assertIsNone(hook(lab, "app", "stop", {"stop_hook_active": True}))            # nunca si ya se bloqueó en este turno
            out = hook(lab, "app", "stop")
            self.assertEqual(out["decision"], "block")
            self.assertIn(t, out["reason"])
            self.assertIn("/arkana-messaging:get --pending", out["reason"])
            self.assertIsNone(hook(lab, "app", "stop"))                                        # una sola vez por mensaje y sesión
            q = lab.put("arkana", "question", "¿Qué endpoint usa el cliente hoy?", "app")
            self.assertEqual(hook(lab, "app", "stop")["decision"], "block")                    # mensaje nuevo: puede bloquear otra vez
            self.assertIn(q, lab.jload(lab.store("sessions/s1.json"))["reminded"])

    def test_stop_no_bloquea_lo_que_el_hook_ya_inyecto_completo(self):
        with Lab() as lab:
            ins, cri = lab.file("i.txt", "a\n"), lab.file("c.txt", "b\n")
            lab.put("arkana", "task", "Tarea ya inyectada", "app", ("--instructions-file", ins, "--criteria-file", cri))
            start(lab, "app")
            self.assertIsNone(hook(lab, "app", "stop"))                                        # leída al abrir: el modelo ya la tiene

    def test_latido_por_ejecucion(self):
        with Lab() as lab:
            hook(lab, "app", "prompt-submit", {"sessionId": "abc-123"})
            hb = lab.jload(lab.store("sessions/abc-123.json"))
            self.assertEqual((hb["actor"], hb["event"], hb["started"]), ("app", "prompt-submit", True))
            self.assertTrue(hb["ts"].endswith("Z"))

    def test_silencio_en_worker_fuera_de_componente_y_con_entrada_basura(self):
        with Lab() as lab:
            lab.put("api", "notice", "Aviso para app que no debe verse", "app")
            self.assertIsNone(hook(lab, "app", "session-start", env={"ARKANA_WORKER": "1"}))
            self.assertIsNone(hook(lab, "fuera", "session-start"))
            r = subprocess.run([sys.executable, "-I", HOOKS, "prompt-submit"], input="{no json", capture_output=True, text=True, env=lab.env, cwd=lab.cwd("app"))
            self.assertEqual((r.returncode, r.stdout), (0, ""))
            self.assertFalse(os.path.exists(lab.store("sessions/s1.json")))                    # el worker no deja ni latido

    def test_nunca_usa_git(self):
        with Lab() as lab:
            bindir = os.path.join(lab.root, "bin"); os.makedirs(bindir)
            marca = os.path.join(lab.root, "git-usado")
            with open(os.path.join(bindir, "git"), "w") as f:
                f.write(f"#!/bin/sh\ntouch {marca}\nsleep 30\n")
            os.chmod(os.path.join(bindir, "git"), 0o755)
            lab.put("api", "notice", "Aviso para app sin git", "app")
            env = {"PATH": bindir + os.pathsep + os.environ["PATH"]}
            for ev in ("session-start", "prompt-submit", "pre-compact", "stop"):
                hook(lab, "app", ev, env=env)
            self.assertFalse(os.path.exists(marca))


if __name__ == "__main__":
    unittest.main()
