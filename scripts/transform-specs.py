#!/usr/bin/env python3
"""Regenera la tabla `## Skills` de `specs/<plugin>.md` desde los SKILL.md ya portados (idempotente) y añade la nota de port.

Uso: transform-specs.py [--check] [plugin ...]   (sin plugins: todos los que tienen spec y carpeta)
Con --check no escribe y sale con 1 si algún spec está desactualizado.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NOTE = "> **Port:** adaptado a GitHub Copilot CLI (ver `PORT.md`); la tabla de skills se genera con `scripts/transform-specs.py`."


def skills(plugin):
    rows = []
    for f in sorted((ROOT / "plugins" / plugin / "skills").glob("*/SKILL.md")):
        text = f.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        meta = yaml.safe_load(m.group(1)) if m else {}
        desc = " ".join(str(meta.get("description", "")).split()).replace("|", "\\|")
        rows.append(f"| `{meta.get('name', f.parent.name)}` | {meta.get('version', '')} | {desc} |")
    return rows


def render(plugin, text):
    head = "| Skill | Versión | Descripción |\n|-------|---------|-------------|\n"
    block = head + "\n".join(skills(plugin)) + "\n"
    new, n = re.subn(r"(## Skills\n\n).*?(\n---\n)", lambda m: m.group(1) + block + m.group(2), text, count=1, flags=re.S)
    if n != 1:
        raise SystemExit(f"{plugin}: no se encontró la sección '## Skills'")
    if NOTE not in new:
        new = re.sub(r"(> \*\*Estado:\*\*[^\n]*\n)", lambda m: m.group(1) + "\n" + NOTE + "\n", new, count=1)
    return new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("plugins", nargs="*")
    args = ap.parse_args()
    names = args.plugins or sorted(p.stem for p in (ROOT / "specs").glob("*.md") if (ROOT / "plugins" / p.stem / "skills").is_dir())
    stale = []
    for name in names:
        path = ROOT / "specs" / f"{name}.md"
        old = path.read_text(encoding="utf-8")
        new = render(name, old)
        if new != old:
            stale.append(name)
            if not args.check:
                path.write_text(new, encoding="utf-8")
    print(("desactualizados: " if args.check else "actualizados: ") + (", ".join(stale) or "ninguno"))
    return 1 if (args.check and stale) else 0


if __name__ == "__main__":
    sys.exit(main())
