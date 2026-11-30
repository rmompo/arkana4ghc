---
name: done
description: "Cierra una tarea de la lista (o la reabre con --reopen). Acepta --dry-run y --json. Also invoked explicitly as /arkana-todo:done"
allowed-tools: []
version: 34
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-todo:done

```bash
python3 "<SKILL_DIR>/../../scripts/lib/todo.py" done --id AT-001 [--reopen] [--dry-run] [--json]
```

Guarda la fecha de cierre; `--reopen` la borra y deja la tarea en `pending`. Para otros estados (`in-progress`, `paused`, `blocked`, `rejected`) usa `/arkana-todo:modify --status`. Una tarea borrada no se puede cerrar: restáurala antes con `/arkana-todo:modify --restore`. Es idempotente.
