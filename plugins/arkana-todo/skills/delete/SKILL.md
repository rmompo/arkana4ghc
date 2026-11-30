---
name: delete
description: "Borra una tarea de forma lógica (queda con estado removed, se oculta de list y se conserva). Se recupera con modify --restore. Pide confirmación. Acepta --dry-run y --json. Also invoked explicitly as /arkana-todo:delete"
allowed-tools: [ask_user]
version: 36
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-todo:delete

1. Confirma con `ask_user` qué tarea (id y título) se va a borrar.
2. `python3 "<SKILL_DIR>/../../scripts/lib/todo.py" delete --id AT-001` (`--dry-run` para ensayar).
3. Recuerda que `/arkana-todo:modify --id AT-001 --restore` la recupera.
