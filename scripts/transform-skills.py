#!/usr/bin/env python3
"""Transforma los SKILL.md heredados de Claude Code a Copilot CLI (Ola 0).

Idempotente. Aplica D-18 (raíz del plugin), D-20 (ask_user), S1-bis (description
entrecomillada). Uso: transform-skills.py [--check] [raiz-del-repo]
"""
import json
import re
import sys
from pathlib import Path

ROOT_VAR = "${CLAUDE_PLUGIN_ROOT}"
SKILL_DIR = "<SKILL_DIR>"
MARK = "<!-- arkana-port:skill-root -->"
NOTE_ROOT = (
    f"{MARK}\n"
    f"> **Rutas:** `{SKILL_DIR}` es el directorio base de esta skill (el que Copilot indica al cargarla). "
    f"La raíz del plugin es `{SKILL_DIR}/../..`. Sustituye `{SKILL_DIR}` por su ruta absoluta antes de ejecutar nada.\n"
)
NOTE_ASK = (
    "> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible "
    "(`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.\n"
)
FM_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def quote_description(line):
    value = line[len("description:"):].strip()
    if value[:1] in ('"', "'", ">", "|"):
        return line
    return "description: " + json.dumps(value, ensure_ascii=False)


def transform(text):
    m = FM_RE.match(text)
    if not m:
        raise ValueError("sin frontmatter")
    fm_lines = []
    uses_ask = False
    for line in m.group(1).split("\n"):
        if line.startswith("description:"):
            line = quote_description(line)
        elif line.startswith("allowed-tools:") and "AskUserQuestion" in line:
            line = line.replace("AskUserQuestion", "ask_user")
            uses_ask = True
        fm_lines.append(line)
    body = text[m.end():]
    uses_ask = uses_ask or "AskUserQuestion" in body
    body = body.replace("AskUserQuestion", "ask_user").replace(ROOT_VAR, SKILL_DIR + "/../..")
    notes = ""
    if MARK not in body:
        notes += NOTE_ROOT
    if uses_ask and NOTE_ASK not in body:
        notes += NOTE_ASK
    if notes:
        body = "\n" + notes + body if not body.startswith("\n") else "\n" + notes + body
    return "---\n" + "\n".join(fm_lines) + "\n---\n" + body


def main(argv):
    check = "--check" in argv
    args = [a for a in argv if not a.startswith("--")]
    repo = Path(args[0] if args else Path(__file__).resolve().parent.parent)
    changed = 0
    for f in sorted(repo.glob("plugins/*/skills/*/SKILL.md")):
        old = f.read_text(encoding="utf-8")
        new = transform(old)
        if new != old:
            changed += 1
            if not check:
                f.write_text(new, encoding="utf-8")
    print(f"{'pendientes' if check else 'transformadas'}: {changed}")
    return 1 if (check and changed) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
