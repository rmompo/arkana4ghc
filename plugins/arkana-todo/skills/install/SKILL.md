---
name: install
description: "Primera puesta en marcha - crea la lista de tareas (.arkana/arkana-todo/todos.json) si falta. Repetible. Acepta --dry-run y --json. Also invoked explicitly as /arkana-todo:install"
allowed-tools: []
version: 14
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-todo:install

```bash
python3 "<SKILL_DIR>/../../scripts/lib/todo.py" install [--dry-run] [--json]
```

Crea el almacén vacío. No toca nada más; si ya existe lo dice y termina.
