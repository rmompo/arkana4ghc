"""Guardia de permisos de Arkana para GitHub Copilot CLI (hook `preToolUse`).

Aplica el modelo R/E/W de `permissions.py` a cada llamada a herramienta antes de ejecutarse, más reglas fijas:
  · `.arkana/.credentials`: ni leer ni escribir; el estado de arkana-agentic no se edita (lo escribe agentic.sh).
  · Un commit con `Co-authored-by` se deniega (política de commits, D-10).
  · ARKANA no lanza `copilot -p` directamente (los workers los lanza agentic.sh); las decisiones humanas de agentic.sh piden confirmación.
Para `bash` el análisis es de mejor esfuerzo (redirecciones y comandos de escritura habituales); no sustituye al sandbox ni a `--deny-tool` en los workers.
Todo lo que no cae en una regla se deja pasar (el motor de permisos de Copilot decide). Sin red ni dependencias.
"""
import os
import re
import shlex

import permissions as P

READ_TOOLS = {"view", "glob", "grep", "rg", "read", "read_file", "list_dir", "ls", "search"}
SHELL_TOOLS = {"bash", "shell", "powershell", "sh"}
WRITE_HINT = re.compile(r"(edit|create|write|patch|replace|delete|remove|rename|move|insert|append)")
SEARCH_TOOLS = {"grep", "rg", "search"}
PATH_KEYS = ("path", "file_path", "filePath", "filepath", "file", "filename", "old_path", "new_path", "oldPath", "newPath",
             "target", "destination", "dest", "directory", "dir", "paths", "files")
PATCH_RX = re.compile(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$", re.M)

PUNCT = set(";&|<>()")
SEPARATORS = {";", "&&", "||", "|", "&", "|&", "(", ")"}
WRAPPERS = {"sudo", "env", "command", "nohup", "time", "exec", "nice", "builtin"}
WRITE_ALL = {"rm", "rmdir", "touch", "mkdir", "tee", "truncate", "chmod", "chown", "chgrp", "shred", "unlink", "mv"}
WRITE_LAST = {"cp", "ln", "install", "rsync"}
GIT_WRITE = {"add", "commit", "rm", "mv", "checkout", "restore", "reset", "clean", "apply", "merge", "rebase", "cherry-pick", "stash", "pull", "switch", "revert", "am"}
HUMAN_RX = re.compile(r"agentic\.sh\s+(?:" + "|".join(re.escape(h) for h in P.HUMAN_DECISIONS) + r")\b")
COAUTHOR_RX = re.compile(r"co-authored-by\s*:", re.I)
CRED_GLOB_RX = re.compile(r"\.cr[\w]*[*?\[]|\.arkana/\.[\w]*[*?\[]")                                          # `.arkana/.cred*`, `.arkana/.[c]redentials`
CRED_DUMP_RX = re.compile(r"arkana-exec\.sh\b[^;&|\n]*?--\s+(?:printenv|env|set|declare|export)\b|\bgit\s+credential\s+(?:fill|get)\b")
GIT_COMMIT_RX = re.compile(r"(?:^|[\s;&|(])git\b[^;&|\n]*?\bcommit\b")
COPILOT_PROMPT_RX = re.compile(r"(?:^|[\s;&|(/])copilot\b[^;&|\n]*?\s(?:-p|--prompt(?:=|\s)|-i|--interactive)(?=\s|=|$)")
HEREDOC_RX = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)


def classify(tool_name):
    """'read' | 'write' | 'shell' | 'other' según el nombre de la herramienta de Copilot."""
    n = str(tool_name or "").lower()
    if n in SHELL_TOOLS:
        return "shell"
    if n in READ_TOOLS:
        return "read"
    if n.endswith("_bash") or n in ("task", "skill", "ask_user", "web_fetch", "sql", "report_intent", "store_memory"):
        return "other"
    return "write" if WRITE_HINT.search(n) else "other"


def tool_paths(args):
    """Rutas que nombra una herramienta de ficheros (campos habituales y cabeceras de apply_patch)."""
    res = []
    if isinstance(args, dict):
        for k in PATH_KEYS:
            v = args.get(k)
            res += [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x]
        for v in args.values():
            if isinstance(v, str) and "*** " in v:
                res += PATCH_RX.findall(v)
    return res


def resolve(path, cwd):
    p = os.path.expanduser(path)
    return os.path.normpath(p if os.path.isabs(p) else os.path.join(cwd or "/", p))


def rules_for(ws, actor):
    """Reglas del actor; sin actor (cwd fuera de toda pieza) solo las fijas."""
    if actor:
        return P.expected(ws, actor)
    st = ws.state
    return {"allow": [], "deny": [P.fmt("Read", os.path.join(st, ".credentials"), False), P.fmt("Edit", os.path.join(st, ".credentials"), False),
                       P.fmt("Edit", os.path.join(st, "arkana-agentic"))]}


def deny_reason(ws, actor, tool, path):
    cred = os.path.join(ws.state, ".credentials")
    who = f"{actor.upper() if actor else 'esta sesión'}"
    if os.path.normpath(path) == cred:
        return "Arkana: las credenciales (.arkana/.credentials) no se leen ni se escriben desde una sesión; usa los scripts del plugin."
    if os.path.normpath(path).startswith(os.path.join(ws.state, "arkana-agentic")):
        return "Arkana: el estado de arkana-agentic lo escribe solo agentic.sh; no lo edites a mano."
    return (f"Arkana: {who} no puede {'leer' if tool == 'Read' else 'editar'} {path} según el modelo de permisos R/E/W "
            "(ver /arkana-workspace:rew-grants). Pide el cambio a la pieza propietaria o hazlo desde ella.")


def check_path(ws, actor, tool_name, path, cwd=None):
    """(decisión, motivo) de una herramienta de ficheros sobre `path`; decisión 'deny' o None."""
    kind = classify(tool_name)
    if kind not in ("read", "write"):
        return None, ""
    tool = "Read" if kind == "read" else "Edit"
    p = resolve(path, cwd)
    rules = rules_for(ws, actor)
    if P.decide(rules, tool, p) == "deny":
        return "deny", deny_reason(ws, actor, tool, p)
    if str(tool_name).lower() in SEARCH_TOOLS and p == os.path.normpath(ws.state):
        return "deny", "Arkana: no busques dentro de .arkana (contiene credenciales); busca en una subcarpeta concreta."
    return None, ""


# ---------------------------------------------------------------- bash

def tokenize(cmd):
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""
        return list(lex)
    except ValueError:
        return cmd.split()


def segments(cmd):
    """Divide un comando en tramos de tokens (por `;`, `&&`, `||`, `|`, saltos de línea), sin los cuerpos de heredoc."""
    cmd = HEREDOC_RX.sub("<<HEREDOC", cmd).replace("\n", " ; ")
    segs, cur = [], []
    for t in tokenize(cmd):
        if t in SEPARATORS:
            if cur:
                segs.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        segs.append(cur)
    return segs


def is_redirect(tok):
    return bool(tok) and set(tok) <= PUNCT and ">" in tok


def segment_writes(seg, cwd):
    """(rutas escritas, cwd tras el tramo, [(dir, subcomando git)]) de un tramo de tokens."""
    paths, git_ops, i = [], [], 0
    toks = []
    while i < len(seg):                                     # separa redirecciones del resto
        if is_redirect(seg[i]) and i + 1 < len(seg):
            paths.append(resolve(seg[i + 1], cwd)); i += 2
            continue
        toks.append(seg[i]); i += 1
    while toks and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]) or toks[0] in WRAPPERS):
        toks = toks[1:]
    if toks and os.path.basename(toks[0]) == "timeout" and len(toks) > 2:
        toks = toks[2:]
    if not toks:
        return paths, cwd, git_ops
    cmd, args = os.path.basename(toks[0]), toks[1:]
    opts_off = [a for a in args if not a.startswith("-")]
    if cmd == "cd":
        return paths, (resolve(opts_off[0], cwd) if opts_off else cwd), git_ops
    if cmd in WRITE_ALL:
        paths += [resolve(a, cwd) for a in opts_off]
    elif cmd in ("sed", "perl") and any(a == "--in-place" or (a.startswith("-") and not a.startswith("--") and "i" in a) or a.startswith("-i") for a in args):
        paths += [resolve(a, cwd) for a in opts_off[1:]]
    elif cmd in WRITE_LAST and opts_off:
        dest = next((args[j + 1] for j, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
        paths.append(resolve(dest or opts_off[-1], cwd))
    elif cmd == "dd":
        paths += [resolve(a[3:], cwd) for a in args if a.startswith("of=")]
    elif cmd == "git":
        d, j = cwd, 0
        while j < len(args):
            if args[j] == "-C" and j + 1 < len(args):
                d = resolve(args[j + 1], d); j += 2
            elif args[j].startswith("-"):
                j += 1
            else:
                break
        if j < len(args) and args[j] in GIT_WRITE:
            git_ops.append((d, args[j]))
    return paths, cwd, git_ops


def check_bash(ws, actor, cwd, command):
    """(decisión, motivo) para un comando de shell; decisión 'deny', 'ask' o None."""
    cred = os.path.join(ws.state, ".credentials")
    plano = re.sub(r"[\"'\\]", "", command)                              # sin comillas ni barras: `.cr""edentials` o `.cred\entials`
    if ".credentials" in plano or cred in plano or CRED_GLOB_RX.search(plano):
        return "deny", deny_reason(ws, actor, "Read", cred)
    if CRED_DUMP_RX.search(plano):
        return "deny", "Arkana: no se vuelcan las credenciales (`arkana-exec.sh … printenv/env/set`, `git credential fill`)."
    if GIT_COMMIT_RX.search(command) and COAUTHOR_RX.search(command):
        return "deny", ("Arkana: los commits no llevan trailer Co-authored-by (tampoco el de Copilot). Repite el commit sin ese trailer "
                        "y con el formato de la convención de la pieza.")
    if actor == "arkana" and COPILOT_PROMPT_RX.search(command):
        return "deny", "Arkana: ARKANA no lanza `copilot -p` directamente; los workers los lanza agentic.sh (arkana-agentic)."
    rules = rules_for(ws, actor)
    cur = cwd or os.getcwd()
    for seg in segments(command):
        paths, cur, git_ops = segment_writes(seg, cur)
        for p in paths:
            if P.decide(rules, "Edit", p) == "deny":
                return "deny", deny_reason(ws, actor, "Edit", p)
        for d, _op in git_ops:
            if P.decide(rules, "Edit", os.path.join(d, ".git", "HEAD")) == "deny":
                return "deny", deny_reason(ws, actor, "Edit", d)
    if HUMAN_RX.search(command):
        return "ask", "Arkana: esta decisión (aprobar, rechazar, política o integración) la toma una persona; confírmala."
    return None, ""


def decide_tool(ws, actor, cwd, tool_name, args):
    """(decisión, motivo) de una llamada a herramienta; ('deny'|'ask'|None, motivo)."""
    kind = classify(tool_name)
    if kind == "shell":
        cmd = args.get("command") if isinstance(args, dict) else None
        return check_bash(ws, actor, cwd, cmd) if isinstance(cmd, str) else (None, "")
    if kind in ("read", "write"):
        for p in tool_paths(args):
            d, why = check_path(ws, actor, tool_name, p, cwd)
            if d:
                return d, why
            real = os.path.realpath(resolve(p, cwd))                 # un enlace simbólico no debe saltarse las reglas
            if real != resolve(p, cwd):
                d, why = check_path(ws, actor, tool_name, real, cwd)
                if d:
                    return d, why
    return None, ""
