---
name: check
description: "Valida la lista de tareas de solo lectura - campos obligatorios, ids únicos, estados, prioridades, fechas y contador; avisa de las tareas vencidas. Nunca corrige. Acepta --json. Also invoked explicitly as /arkana-todo:check"
allowed-tools: []
version: 19
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-todo:check

```bash
python3 "<SKILL_DIR>/../../scripts/lib/todo.py" validate [--json]
```

Un `FAIL` por problema de tarea y `WARN` si falta el almacén, hay tareas activas vencidas o `valores-antiguos` (estado, prioridad o componente de una versión anterior: `/arkana-todo:fix` los migra). Si todo está `OK`, resume en una línea; si no, propón `/arkana-todo:fix` (contador y campos que faltan) o `/arkana-todo:modify`.
