---
name: fix
description: "Corrige el conocimiento - reconstruye el índice local derivado y crea las carpetas fijas que falten. Para el resto de avisos de check indica qué hacer, sin tocar notas ni documentos. Acepta --dry-run y --json. Also invoked explicitly as /arkana-knowledge:fix"
allowed-tools: []
version: 28
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-knowledge:fix

1. `python3 "<SKILL_DIR>/../../scripts/lib/knowledge.py" install --dry-run` y, si procede, `python3 "<SKILL_DIR>/../../scripts/lib/knowledge.py" install` (carpetas fijas con su `.gitkeep`).
2. `python3 "<SKILL_DIR>/../../scripts/lib/knowledge.py" reindex` reconstruye el índice local (nunca produce conflictos de git: no se versiona).
3. Para lo demás, **no corrijas a mano**: sha256 que no coincide (el original cambió: `ingest reconvert` o reingerir), huérfanos en `arkana-docs/src/` (`/arkana-knowledge:ingest`; si no son documentos —código fuente, dependencias, un proyecto de ejemplo—, declararlos en `arkana-docs/.arkanaignore`: es decisión del equipo, no la tomes tú), originales sueltos fuera de `src/`, `md/` y `out/` (`WARN|suelto`: `/arkana-evolve:apply` los mueve), un render de `arkana-docs/out/` sin su `.md` fuente (`WARN|out`: crea el `.md` o borra el render), catálogo antiguo o ids no UUID (`/arkana-evolve:apply`), puntero git-lfs (pide a la persona usuaria instalar git-lfs y ejecutar `git lfs pull`).
