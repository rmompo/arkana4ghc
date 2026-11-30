---
name: add
description: "Añade una tarea a la lista de pendientes con prioridad, vencimiento y uno o varios componentes (lista separada por comas; * = todos) opcionales. Antes busca si ya existe una equivalente. Acepta --dry-run y --json. Also invoked explicitly as /arkana-todo:add"
allowed-tools: [ask_user]
version: 30
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-todo:add

## Pasos

1. Reúne con `ask_user` lo que no dio el usuario: **título** (obligatorio), **prioridad** (`critical` · `high` · `medium` por defecto · `low`), **vencimiento** (`AAAA-MM-DD`), **componente(s)** (uno o **varios** separados por comas, p. ej. `m3wa,m3mf`; cada uno alias, carpeta o módulo del manifiesto, o `arkana`; `*` para todos, que **no se combina** con otros; por defecto `*`) y **notas**. Sin secretos.
2. Comprueba duplicados: `python3 "<SKILL_DIR>/../../scripts/lib/todo.py" list --status all`. Si hay una equivalente, usa `/arkana-todo:modify` y dilo.
3. Crea: `python3 "<SKILL_DIR>/../../scripts/lib/todo.py" add --title "<título>" --priority medium --due 2026-12-01 --component api[,m3mf] --notes "..."` (`--dry-run` para ensayar).
4. Nace en estado `pending`. Resume: id, título, prioridad, componente y vencimiento.
