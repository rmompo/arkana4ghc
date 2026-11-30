---
name: apply
description: "Aplica las migraciones pendientes de Arkana (registro del proyecto con UUID, carpetas fijas, modelo de estados y componentes como lista de las tareas, `/.arkana/` en el `.gitignore`, `arkana-docs/` en `src/`, `md/` y `out/`, la plantilla `arkana-docs/.arkanaignore`…) en orden y, después, los actualizadores de la máquina (p. ej. la copia de la statusline en ~/.copilot y el registro de workspaces de usuario en ~/.arkana), de forma idempotente y con copia de seguridad. Siempre ensaya primero con --dry-run y pide confirmación; nunca hace commit ni push. Acepta --dry-run, --to N y --json. Also invoked explicitly as /arkana-evolve:apply"
allowed-tools: [ask_user]
version: 2
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-evolve:apply

Lleva esta instalación de Arkana al layout más reciente y deja al día esta máquina. Cada migración y cada actualizador es idempotente: repetir `apply` no cambia nada. Es lo que debe ejecutar cada terminal tras actualizar los plugins de Arkana.

## Pasos

1. Estado: `python3 "<SKILL_DIR>/../../scripts/lib/evolve.py" check`. Si todo está `OK`, dilo en una línea y termina.
2. Ensayo: `python3 "<SKILL_DIR>/../../scripts/lib/evolve.py" apply --dry-run` y enseña qué se crearía o cambiaría (líneas `DRY`).
3. Pide confirmación con `ask_user` («Aplicar» / «Cancelar»). Explica el ámbito: **compartido** = ficheros versionados del repo de ARKANA; **local** = `.arkana/` (deja copia `tar.gz` en `.arkana/arkana-workspace/bak/`).
4. Aplica: `python3 "<SKILL_DIR>/../../scripts/lib/evolve.py" apply` (`--to N` para parar en una migración concreta).
5. El resultado puede traer líneas `u001` (**actualizadores de máquina**): `apply` deja al día lo de esta máquina que queda fuera del repo, p. ej. la copia de la statusline de `~/.copilot` si es distinta de la del plugin `arkana-statusline` (ejecuta su `fix`). Son idempotentes y no tocan el repo; un `FAIL` de `u001` se explica y se resuelve con `/arkana-statusline:fix`, sin deshacer lo migrado. Si trae `WARN|0007:versionado`, ficheros de `.arkana/` ya estaban en git: explica que hay que quitarlos con `git rm -r --cached .arkana` y rotar las credenciales (no lo hagas tú).
6. Resume y recuerda: **queda sin commitear**. Una sola persona migra, revisa `git status`, commitea y empuja; el resto hace pull y vuelve a ejecutar `/arkana-evolve:apply` (solo se aplica su parte local, sin regenerar UUID).

## Reglas

- Nunca hagas `commit`, `push` ni `git add` por tu cuenta.
- Con código de salida 3 (sin git, o cambios sin commitear en lo que va a escribir la migración) no fuerces nada: explica la causa y deja que el usuario la resuelva.
- Si una migración necesita una herramienta que no está instalada, **pídesela al usuario** (cuál, para qué y el comando exacto); no la instales.
