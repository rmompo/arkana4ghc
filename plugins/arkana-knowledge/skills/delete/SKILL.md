---
name: delete
description: "Borra una nota de forma lógica - queda con state deleted, se oculta de query y se conserva; el borrado queda en su Changelog y se deshace con modify --restore. Pide confirmación. Acepta --dry-run y --json. Also invoked explicitly as /arkana-knowledge:delete"
allowed-tools: []
version: 12
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-knowledge:delete

1. **Confirma con el usuario** qué nota (título, UUID) y por qué.
2. `python3 "<SKILL_DIR>/../../scripts/lib/knowledge.py" delete --id <uuid|slug> --reason "<motivo>"` (`--dry-run` para ensayar).
3. Resume: queda oculta de `query` (solo `--include-deleted` la muestra) y sin commitear. Los documentos no se borran con este skill: son originales del cliente.
