#!/usr/bin/env python3
"""Lints del port a Copilot CLI. Uso: lint-port.py [--only skills,manifests,hooks] [raiz]

Salida 0 si no hay fallos. Los grupos se activan por ola; `hooks` aún falla
hasta que se portan los hooks (Olas 2-4).
"""
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

HOOK_EVENTS = {
    "sessionStart", "sessionEnd", "userPromptSubmitted", "userPromptTransformed",
    "preToolUse", "permissionRequest", "postToolUse", "postToolUseFailure",
    "agentStop", "subagentStart", "subagentStop", "preCompact", "notification",
    "errorOccurred", "preMcpToolCall",
}
FM_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)
SKILL_FORBIDDEN = ["${CLAUDE_PLUGIN_ROOT}", "CLAUDE_PLUGIN_ROOT", "AskUserQuestion", "/reload-plugins"]


def lint_skills(repo, fails):
    skills = sorted(repo.glob("plugins/*/skills/*/SKILL.md"))
    if len(skills) != 63:
        fails.append(f"skills: se esperaban 63, hay {len(skills)}")
    for f in skills:
        rel = f.relative_to(repo)
        text = f.read_text(encoding="utf-8")
        m = FM_RE.match(text)
        if not m:
            fails.append(f"{rel}: sin frontmatter")
            continue
        try:
            if yaml is not None:
                fm = yaml.safe_load(m.group(1))
            else:
                fm = {"name": "x", "description": "x"}
                for line in m.group(1).split("\n"):
                    if line.startswith("description:") and line[12:].strip()[:1] not in ('"', "'", ">", "|") and ": " in line[12:]:
                        raise ValueError("description sin comillas con ': '")
        except Exception as e:
            fails.append(f"{rel}: YAML inválido ({str(e).splitlines()[0]})")
            continue
        if not isinstance(fm, dict) or not isinstance(fm.get("description"), str) or not fm.get("name"):
            fails.append(f"{rel}: faltan name/description como texto")
        elif len(fm["description"]) > 1024:
            fails.append(f"{rel}: description > 1024")
        for bad in SKILL_FORBIDDEN:
            if bad in text:
                fails.append(f"{rel}: contiene {bad}")
        if "<!-- arkana-port:skill-root -->" not in text:
            fails.append(f"{rel}: falta la línea de raíz del plugin")
        if "<SKILL_DIR>" in text.split("<!-- arkana-port:skill-root -->", 1)[0]:
            fails.append(f"{rel}: <SKILL_DIR> usado antes de definirlo")


def lint_manifests(repo, fails):
    mk = repo / ".github/plugin/marketplace.json"
    if (repo / ".claude-plugin").exists() or list(repo.glob("plugins/*/.claude-plugin")):
        fails.append("manifiestos: quedan .claude-plugin/")
    try:
        data = json.loads(mk.read_text(encoding="utf-8"))
    except Exception as e:
        fails.append(f"marketplace.json inválido: {e}")
        return
    plugins = data.get("plugins", [])
    if len(plugins) != 9:
        fails.append(f"marketplace: se esperaban 9 plugins, hay {len(plugins)}")
    for p in plugins:
        pj = repo / p["source"] / ".github/plugin/plugin.json"
        try:
            d = json.loads(pj.read_text(encoding="utf-8"))
        except Exception as e:
            fails.append(f"{pj.relative_to(repo)}: {e}")
            continue
        if d.get("name") != p["name"]:
            fails.append(f"{pj.relative_to(repo)}: name != {p['name']}")
        if "$schema" in d:
            fails.append(f"{pj.relative_to(repo)}: $schema prohibido")
    if (repo / "specs/catalog.json").exists():
        fails.append("specs/catalog.json no debe existir (D-14)")


PORTED_HOOKS = {"arkana-workspace", "arkana-messaging", "arkana-knowledge", "arkana-statusline", "arkana-agentic"}     # plugins con hooks ya portados a Copilot; ampliar al portar cada ola


def lint_hooks(repo, fails):
    for f in sorted(repo.glob("plugins/*/hooks/hooks.json")):
        plugin = f.parent.parent.name
        if plugin not in PORTED_HOOKS:
            continue
        rel = f.relative_to(repo)
        try:
            hooks = json.loads(f.read_text(encoding="utf-8")).get("hooks", {})
        except Exception as e:
            fails.append(f"{rel}: {e}")
            continue
        for ev in hooks:
            if ev not in HOOK_EVENTS:
                fails.append(f"{rel}: evento no camelCase/desconocido: {ev}")
        txt = f.read_text(encoding="utf-8")
        for bad in ("hookSpecificOutput", "systemMessage"):
            if bad in txt:
                fails.append(f"{rel}: contiene {bad}")
        try:
            declared = json.loads((f.parent.parent / "arkana-plugin.json").read_text(encoding="utf-8")).get("hooks", [])
        except Exception as e:
            fails.append(f"{plugin}/arkana-plugin.json: {e}")
            continue
        if sorted(declared) != sorted(hooks):
            fails.append(f"{plugin}: hooks de arkana-plugin.json {sorted(declared)} != hooks.json {sorted(hooks)}")


GROUPS = {"skills": lint_skills, "manifests": lint_manifests, "hooks": lint_hooks}


def main(argv):
    only = list(GROUPS)
    args = []
    it = iter(argv)
    for a in it:
        if a == "--only":
            only = next(it).split(",")
        else:
            args.append(a)
    repo = Path(args[0] if args else Path(__file__).resolve().parent.parent)
    fails = []
    for g in only:
        GROUPS[g](repo, fails)
    for f in fails:
        print("FAIL", f)
    print(f"lint-port [{','.join(only)}]: {len(fails)} fallos")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
