---
name: modify
description: "Cambia el título, el texto o el componente de una nota (* = todos), o restaura una borrada con --restore. Acepta --dry-run y --json. Also invoked explicitly as /arkana-note:modify"
allowed-tools: []
version: 16
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-note:modify

```bash
python3 "<SKILL_DIR>/../../scripts/lib/note.py" modify --id AN-001 [--title X] [--text T] [--component C|*] [--restore] [--dry-run]
```

Solo cambia los campos indicados y anota la fecha de modificación. Si no sabes el id, búscalo antes con `/arkana-note:list --status all`. Una nota borrada solo se toca con `--restore`.
