---
name: grant
description: "Concede, retira o lista permisos entre componentes (grants): por ejemplo, que A13X21X tenga R/E/W y commit sobre P1A2. Se guardan en el manifiesto (core/workspace.json), piden confirmación y solo se ejecutan desde ARKANA. Nunca alcanzan credenciales, agentic-state ni core, y un componente de referencia sigue siendo solo lectura. Also invoked explicitly as /arkana-workspace:grant"
allowed-tools: []
version: 1
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-workspace:grant

Gestiona los **grants**: permisos de un componente (`actor`) sobre otro (`target`) que se suman al modelo fijo de `rew-grants`. Se guardan en `grants` de `core/workspace.json` (versionable y exportable) y la guardia `preToolUse` los aplica. **No tiene ningún efecto fuera del manifiesto** (ni ajustes de Copilot ni ficheros en los repos).

Herramienta: `python3 "<SKILL_DIR>/../../scripts/lib/permissions.py" <grant|revoke|grants> [--json]`.

## Reglas

- **Solo desde ARKANA** (la sesión debe estar en la carpeta de ARKANA). El comando lo comprueba y falla en cualquier componente: **un componente no puede concederse permisos a sí mismo ni a otros**; si te lo piden desde un componente, niégate y explica que debe hacerlo ARKANA.
- `actor` y `target` son componentes existentes del manifiesto; **nunca ARKANA**, y actor ≠ target.
- Un grant **nunca** da acceso a `.arkana/.credentials`, `agentic-state` ni `core` (siguen en `deny`), y **no levanta el solo-lectura** de un componente `mode: reference` (el comando lo rechaza).
- Un grant sobre un componente cubre también los componentes anidados en su carpeta.
- Edit y Write van juntas (Edit cubre Write). Sin `--commit`, `git add/commit…` sigue denegado en el repo del target; los commits sin `Co-authored-by` siguen siendo la única forma válida.
- Es idempotente: repetir un grant igual devuelve `unchanged`. Cada cambio hace copia en `arkana-workspace/bak/`.

## Pasos

1. Lee lo actual: `python3 "<SKILL_DIR>/../../scripts/lib/permissions.py" grants [--actor X] [--target Y]`.
2. Para **conceder**, muestra el efecto con `--dry-run`:

   ```bash
   python3 "<SKILL_DIR>/../../scripts/lib/permissions.py" grant --actor <X> --target <Y> [--tools R,E,W] [--commit] --dry-run
   ```
   Sin `--tools` solo se concede lectura (`R`). `--commit` exige `E`.
3. **Confirma con `ask_user`** (actor, target, herramientas y si incluye commit). Sin un sí explícito, no sigas; no lo des por supuesto.
4. Aplica repitiendo el comando sin `--dry-run`. Para **retirar**: `permissions.py revoke --actor <X> --target <Y>` (también tras confirmar con `ask_user`).
5. Verifica con `permissions.py matrix --component <X>` y muestra el resultado.

## Notación

Celda de `matrix`/`rew-grants`: letras **R**ead, **E**dit, **W**rite (mayúscula = concedido, minúscula = pregunta) y una **`c`** minúscula al final si el grant incluye el commit: `REWc`. Un `REW` sin `c` sobre un componente ajeno es un grant sin commit.
