---
name: add
description: "Añade una nota para la persona usuaria con título, texto y componente opcionales (alias, carpeta o módulo; * = todos). Acepta --dry-run y --json. Also invoked explicitly as /arkana-note:add"
allowed-tools: [ask_user]
version: 2
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-note:add

## Pasos

1. Reúne con `ask_user` lo que no dio el usuario: **título** (obligatorio), **texto** (opcional) y **componente** (alias, carpeta o módulo del componente, `arkana` o `*` para todos; por defecto `*`). Sin secretos.
2. Comprueba duplicados: `python3 "<SKILL_DIR>/../../scripts/lib/note.py" list --q "<palabra del título>" --status all`. Si hay una equivalente, usa `/arkana-note:modify` y dilo.
3. Crea: `python3 "<SKILL_DIR>/../../scripts/lib/note.py" add --title "<título>" --text "..." --component api` (`--dry-run` para ensayar).
4. Resume: id, título y componente.
