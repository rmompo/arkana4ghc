#!/usr/bin/env python3
"""Interpreta el JSONL de un worker de Copilot CLI (`copilot -p --output-format json`), línea a línea y mientras se genera.

Eventos que usa (verificados en vivo con Copilot 1.0.117, ver SPIKES-RESULTADOS S14 y S23):
  assistant.turn_start            un turno del modelo (base de `max_turns`)
  tool.execution_start/complete   herramienta y resultado; `success:false` con `result.code == "denied"` = denegación de permisos
  assistant.message               `content` del asistente; el último con contenido y sin `toolRequests` es la respuesta final
  session.usage_checkpoint        `totalNanoAiu` acumulado (créditos = nano / 1e9); solo llega al final, no hay coste en vivo
  result                          `exitCode` y `sessionId`

El texto del modelo nunca se ejecuta ni se interpreta como orden: solo se extrae de él un objeto JSON (el informe) que luego valida el esquema.
"""
import json
import re

MAX_TEXTO = 20000
FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S | re.I)


def extract_report(texto):
    """Objeto JSON del informe dentro de la respuesta final: último bloque ``` con un objeto, o el texto entero, o de la primera `{` a la última `}`."""
    if not isinstance(texto, str) or not texto.strip():
        return None
    candidatos = [m.group(1).strip() for m in FENCE.finditer(texto)][::-1] + [texto.strip()]
    i, j = texto.find("{"), texto.rfind("}")
    if 0 <= i < j:
        candidatos.append(texto[i:j + 1])
    for c in candidatos:
        try:
            d = json.loads(c)
        except ValueError:
            continue
        if isinstance(d, dict):
            return d
    return None


def tool_text(args, clave):
    v = (args or {}).get(clave)
    return v if isinstance(v, str) else ""


class Run:
    """Estado acumulado de un worker. `feed(linea)` devuelve el tipo de evento (o None si la línea no es JSON)."""

    def __init__(self):
        self.turnos = 0
        self.herramientas = 0
        self.nano = None
        self.session_id = None
        self.exit_code = None
        self.modelo = None
        self.texto_final = ""
        self.denegaciones = []
        self.errores = []
        self.vistos = 0
        self._inicio = {}

    def feed(self, linea):
        try:
            ev = json.loads(linea)
        except ValueError:
            return None
        if not isinstance(ev, dict):
            return None
        self.vistos += 1
        t, d = ev.get("type"), ev.get("data") or {}
        if t == "assistant.turn_start":
            self.turnos += 1
        elif t == "tool.execution_start":
            self.herramientas += 1
            self._inicio[d.get("toolCallId")] = (d.get("toolName"), d.get("arguments") or {})
        elif t == "tool.execution_complete" and d.get("success") is False:
            res = d.get("result") or d.get("error") or {}
            if isinstance(res, dict) and res.get("code") == "denied":
                nombre, args = self._inicio.get(d.get("toolCallId"), (None, {}))
                self.denegaciones.append({
                    "herramienta": nombre, "ruta": args.get("path") if isinstance(args.get("path"), str) else None,
                    "texto": (tool_text(args, "file_text") or tool_text(args, "new_str"))[:300],
                    "motivo": str(res.get("message") or "")[:300]})
        elif t == "assistant.message":
            if d.get("model"):
                self.modelo = d["model"]
            if isinstance(d.get("content"), str) and d["content"].strip() and not d.get("toolRequests"):
                self.texto_final = d["content"]
        elif t == "session.usage_checkpoint":
            n = d.get("totalNanoAiu")
            if isinstance(n, (int, float)):
                self.nano = float(n)
        elif t == "result":
            self.session_id = ev.get("sessionId") or self.session_id
            if isinstance(ev.get("exitCode"), int):
                self.exit_code = ev["exitCode"]
        elif t in ("session.error", "error"):
            self.errores.append(str(d.get("message") or ev.get("message") or "")[:300])
        return t

    @property
    def creditos(self):
        return round(self.nano / 1e9, 4) if self.nano is not None else None

    def resultado(self):
        """Lo que se guarda en el informe crudo del intento. `informe` es el objeto JSON de la respuesta final (aún sin validar)."""
        return {"session_id": self.session_id, "exit_code": self.exit_code, "modelo": self.modelo, "turnos": self.turnos,
                "herramientas": self.herramientas, "creditos": self.creditos, "denegaciones": self.denegaciones,
                "errores": self.errores, "eventos": self.vistos, "texto_final": self.texto_final[:MAX_TEXTO],
                "informe": extract_report(self.texto_final)}
