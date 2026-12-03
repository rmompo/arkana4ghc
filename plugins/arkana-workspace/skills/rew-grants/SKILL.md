---
name: rew-grants
description: "Muestra la matriz de permisos R/E/W entre ARKANA y los componentes (el modelo, generado desde el manifiesto) y comprueba que la guardia de permisos (hook preToolUse del plugin arkana-workspace) la está aplicando. Solo lectura (los permisos entre componentes se cambian con `/arkana-workspace:grant`); sirve también para regenerar la tabla de organizacion-proyecto.md. Also invoked explicitly as /arkana-workspace:rew-grants"
allowed-tools: []
version: 32
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-workspace:rew-grants

Muestra **lo que debe poder hacer cada actor** (modelo generado desde `core/workspace.json`) y comprueba que **la guardia lo hace cumplir**. **No modifica nada.**

Copilot CLI no lee ficheros de permisos por repo: la política **no se escribe en ningún `settings`**, la aplica el hook `preToolUse` de este plugin, que deniega la herramienta fuera del alcance del actor (ediciones y lecturas fuera de su zona, escrituras por shell, `.arkana/.credentials`, commits con `Co-authored-by`). Solo actúa en **carpetas de confianza** de Copilot y mientras el plugin y los hooks estén activos.

Herramienta: `python3 "<SKILL_DIR>/../../scripts/lib/permissions.py" <subcomando>`.

## Pasos

1. Matriz del modelo (filas = actores, columnas = destinos más `.credentials`, `agentic-state` y `core`):

   ```bash
   python3 "<SKILL_DIR>/../../scripts/lib/permissions.py" matrix
   ```
   Celda = las letras de lo que se puede hacer: **R**ead, **E**dit, **W**rite; mayúscula = concedido, minúscula = pregunta (`REW`, `RE`, `R`, `Re`). Una **`c`** minúscula al final (`REWc`) indica que un *grant* incluye el commit en ese repo; `REW` sin `c` sobre un componente ajeno es un grant sin commit. **Lo que no aparece, no se puede.** La diagonal es `REW` para todos, también ARKANA, **salvo en los componentes `mode: reference`**: la columna de un componente de referencia es `Rxx` (solo lectura) para todos los actores, también ARKANA y él mismo. Con `--component <alias>` (repetible) se limita a esas filas; con `--json` sale estructurado; con `--format md` en tabla Markdown. `expected` imprime las reglas `allow`/`deny` de ruta de cada actor.

2. Estado de la guardia (`status`):

   ```bash
   python3 "<SKILL_DIR>/../../scripts/lib/permissions.py" status [--component <alias>] [--json]
   ```
   Por actor, `OK` si la guardia aplica el modelo o `FAIL` con la causa: `plugin-desactivado` (el plugin figura como deshabilitado en los ajustes de Copilot: `copilot plugin enable arkana-workspace@arkana`), `hooks-desactivados` (`disableAllHooks`), `sin-guardia` (el plugin no registra `preToolUse`) o `sonda` (la guardia deja pasar algo que el modelo prohíbe). Un componente que no existe en disco sale como `WARN`.

3. Presenta primero la matriz y luego el estado; los `FAIL` antes que los `WARN`. Si la guardia no está activa, explica la causa y cómo corregirla (activar el plugin o los hooks, y abrir Copilot en una **carpeta de confianza**). Las **decisiones humanas** que pide la guardia (`agentic.sh` aprobar/rechazar planes, cambiar política, integrar) salen como confirmación (`ask`) y nunca las apruebes tú.

## Para documentar

`permissions.py matrix --format md` genera la tabla del modelo para `organizacion-proyecto.md`.

## Reglas

- Solo lectura. No muestres el contenido de ningún fichero de credenciales.
- No existe `apply`: no hay ficheros de permisos que generar. La política vive en `lib/permissions.py` y `lib/guard.py`; una regla nueva se añade ahí, nunca a mano. Los permisos entre componentes son *grants* del manifiesto: `permissions.py grants` los lista y `/arkana-workspace:grant` los cambia (solo desde ARKANA).
