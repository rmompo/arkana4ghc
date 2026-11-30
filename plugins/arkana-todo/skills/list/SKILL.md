---
name: list
description: "Lista las tareas en una tabla por estado (identificador, prioridad, componente, descripcion, estado), ordenadas por prioridad; por defecto no muestra done, rejected ni removed. Filtra por estado, componente, prioridad o vencidas. Solo lectura. Acepta --json. Also invoked explicitly as /arkana-todo:list"
allowed-tools: []
version: 32
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-todo:list

```bash
python3 "<SKILL_DIR>/../../scripts/lib/todo.py" list [--status <estado>[,<estado>...]|all] [--component C[,C...]] [--priority P] [--overdue] [--json]
```

Estados: `pending`, `in-progress`, `paused`, `blocked`, `done`, `rejected`, `removed`. Sin `--status` salen solo los cuatro primeros (los activos); `done`, `rejected` y `removed` solo si se piden (`--status done`, `--status done,rejected` o `--status all`). Con `--component C` (o varios, `C1,C2`) salen las tareas cuya lista incluye alguno de ellos y también las de `*` (todos). La columna `componente` muestra la lista en MAYÚSCULAS (`M3WA, M3MF`).

La salida ya son **tablas Markdown, una por estado** (en el orden de arriba; los estados vacíos no aparecen), con las columnas `identificador | prioridad | componente | descripcion | estado`, y dentro de cada tabla ordenadas por prioridad (`critical`, `high`, `medium`, `low`), luego vencimiento e id. La descripción lleva el vencimiento y `⚠ vencida` si ha pasado. **Pégalas tal cual**, sin reformatear. Con `--json` devuelve el formato común (una línea `INFO` por tarea).
