#!/usr/bin/env python3
"""Sustituciones mecánicas e idempotentes en la documentación (README/specs) del port.

  transform-docs.py [--check] <fichero.md>...

Solo cambia lo que es puramente textual y no depende del contexto:
  - `${CLAUDE_PLUGIN_ROOT}` → `<RAÍZ_DEL_PLUGIN>` (Copilot no la define: se sustituye por la ruta absoluta del plugin);
  - `claude plugin <sub>` → `copilot plugin <sub>` para marketplace/install/update/list/enable/disable/uninstall;
  - `.claude-plugin/` → `.github/plugin/`.
Lo semántico (permisos, hooks, ajustes) se reescribe a mano. Con --check no escribe y sale con 1 si algo cambiaría.
"""
import argparse
import re
import sys

RULES = [
    (re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}"), "<RAÍZ_DEL_PLUGIN>"),
    (re.compile(r"\bclaude plugin (marketplace|install|update|list|enable|disable|uninstall)\b"), r"copilot plugin \1"),
    (re.compile(r"\.claude-plugin/"), ".github/plugin/"),
]


def transform(text):
    for rx, rep in RULES:
        text = rx.sub(rep, text)
    return text


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    dirty = 0
    for f in a.files:
        with open(f, encoding="utf-8") as fh:
            old = fh.read()
        new = transform(old)
        if new != old:
            dirty += 1
            print(f"{'CAMBIARÍA' if a.check else 'OK'}|{f}")
            if not a.check:
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(new)
    return 1 if (a.check and dirty) else 0


if __name__ == "__main__":
    sys.exit(main())
