---
name: install
description: "Primera puesta en marcha - crea el almacén de notas (.arkana/arkana-note/notes.json) si falta. Repetible. Acepta --dry-run y --json. Also invoked explicitly as /arkana-note:install"
allowed-tools: []
version: 1
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-note:install

```bash
python3 "<SKILL_DIR>/../../scripts/lib/note.py" install [--dry-run] [--json]
```

Crea el almacén vacío. No toca nada más; si ya existe lo dice y termina.
