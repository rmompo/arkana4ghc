#!/usr/bin/env python3
"""Ola 5: renombrados mecánicos de arkana-agentic (USD → créditos de Copilot). Idempotente.

Uso: transform-agentic.py [--check]

Cambia los identificadores `*_usd` de la política, los contadores y los registros por su equivalente en créditos. El resto del port (launch, stream, verify,
doctor, hooks, plantillas) es edición manual: este script solo evita 60 sustituciones a mano. Con --check no escribe y sale con 1 si queda algo por cambiar.
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugins", "arkana-agentic")
MAPA = [("total_budget_usd", "total_budget_credits"), ("budget_usd", "budget_credits"), ("gasto_usd", "gasto_credits"), ("cost_usd", "cost_credits"),
        ("workers_usd", "workers_credits"), ("sesiones_usd", "sesiones_credits"), ("total_usd", "total_credits")]
EXT = (".py", ".json", ".md", ".tpl", ".sh")
SALTAR = ("__pycache__",)


def main(argv):
    check = "--check" in argv
    pendientes = []
    for base, dirs, files in os.walk(os.path.realpath(ROOT)):
        dirs[:] = [d for d in dirs if d not in SALTAR]
        for n in files:
            if not n.endswith(EXT):
                continue
            ruta = os.path.join(base, n)
            with open(ruta, encoding="utf-8") as f:
                texto = f.read()
            nuevo = texto
            for a, b in MAPA:
                nuevo = re.sub(r"\b" + a + r"\b", b, nuevo)
            if nuevo != texto:
                pendientes.append(os.path.relpath(ruta, ROOT))
                if not check:
                    with open(ruta, "w", encoding="utf-8") as f:
                        f.write(nuevo)
    for p in pendientes:
        print(("PENDIENTE " if check else "OK ") + p)
    return 1 if (check and pendientes) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
