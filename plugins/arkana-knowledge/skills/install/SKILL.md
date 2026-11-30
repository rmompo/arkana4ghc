---
name: install
description: "Primera puesta en marcha del conocimiento - crea las carpetas fijas arkana-incoming/, arkana-knowledge/, arkana-docs/, arkana-docs/src/, arkana-docs/md/ y arkana-docs/out/ (con .gitkeep) y el índice local; deja además la plantilla `arkana-docs/.arkanaignore` (solo comentarios) si falta. Repetible; nunca instala herramientas. Acepta --dry-run y --json. Also invoked explicitly as /arkana-knowledge:install"
allowed-tools: []
version: 27
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-knowledge:install

```bash
python3 "<SKILL_DIR>/../../scripts/lib/knowledge.py" install [--dry-run] [--json]
```

Crea las carpetas fijas del repo de ARKANA con su `.gitkeep` (y el `.gitignore` de `arkana-incoming/`, que ignora su contenido) y genera el índice local. Los hooks del plugin avisan solos de lo que espera en `arkana-incoming/` (al abrir la sesión y en cada prompt: Copilot no vigila carpetas).

Herramientas opcionales: `poppler-utils` (`pdftotext`, para convertir PDF) y `git-lfs` (si el repo lo usa). **Arkana nunca las instala**: si hacen falta, pide a la persona usuaria que las instale (necesita su contraseña de sudo).
