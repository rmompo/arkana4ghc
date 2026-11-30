"""0011 · Layout 11: las referencias de las tareas y de las notas son `AT-NNN` y `AN-NNN`.

Antes: tareas `t-001` y notas `n-001`. Ahora: `AT-001` (Arkana Task) y `AN-023` (Arkana Note), con el mismo número. La migración reescribe los ids de
`.arkana/arkana-todo/todos.json` y `.arkana/arkana-note/notes.json` (local, por máquina): `t-014` → `AT-014`, `n-003` → `AN-003`. No toca el contador `next` ni ningún otro campo.
Las versiones nuevas de los plugins ya aceptan el formato anterior al teclear (`--id t-014` es la tarea `AT-014`) y al leer, pero una instalación que solo conoce `t-`/`n-` no
reconoce los ids nuevos: por eso el sello (layout 11) avisa de actualizar el plugin. Lo que esté escrito en prosa en otros sitios (una nota, un mensaje) no se reescribe.
"""
import os
import re

from arkana_core import datafiles

ID = "0011"
TITLE = "referencias AT-NNN (tareas) y AN-NNN (notas), desde t-NNN y n-NNN"
SCOPE = ("local",)
LAYOUT = 11
STORES = (("arkana-todo", "todos.json", "tareas", "T"), ("arkana-note", "notes.json", "notas", "N"))


def _file(ctx, plugin, name):
    return os.path.join(ctx.state, plugin, name)


def _data(ctx, plugin, name, key):
    d = datafiles.read_json(_file(ctx, plugin, name), None)
    return d if isinstance(d, dict) and isinstance(d.get(key), list) else None


def _vieja(item, letra):
    return isinstance(item, dict) and isinstance(item.get("id"), str) and re.match(rf"^{letra}-\d+$", item["id"], re.I) is not None


def _nueva(valor, letra):
    n = int(re.match(rf"^{letra}-(\d+)$", valor, re.I).group(1))
    return f"A{letra}-{n:03d}"


def touches(ctx):
    return []                                   # local: lo cubre la copia de seguridad de `.arkana`; nada versionado


def detect(ctx):
    for plugin, name, key, letra in STORES:
        d = _data(ctx, plugin, name, key)
        if d and any(_vieja(x, letra) for x in d[key]):
            return True
    return False


def apply(ctx, rep):
    for plugin, name, key, letra in STORES:
        d = _data(ctx, plugin, name, key)
        if not d:
            continue
        n = 0
        for x in d[key]:
            if _vieja(x, letra):
                x["id"] = _nueva(x["id"], letra)
                n += 1
        if n and not ctx.dry:
            datafiles.atomic_write_json(_file(ctx, plugin, name), d)
        if n:
            rep.add("DRY" if ctx.dry else "OK", f"{ID}:{key}", f"{n} {key} pasan a {'AT' if letra == 'T' else 'AN'}-NNN")


def verify(ctx):
    malos = []
    for plugin, name, key, letra in STORES:
        d = _data(ctx, plugin, name, key)
        malos += [str(x.get("id")) for x in (d or {}).get(key, []) if _vieja(x, letra)]
    return [f"ids con el formato anterior: {', '.join(malos[:5])}"] if malos else []
