# Especificación del plugin: arkana-evolve

> **Estado:** `beta` | **Versión:** `0.6.4`

> **Port:** adaptado a GitHub Copilot CLI (ver `PORT.md`); la tabla de skills se genera con `scripts/transform-specs.py`.

---

## Descripción general

Evolución de una instalación de Arkana: migraciones numeradas, idempotentes y con --dry-run que llevan el layout (carpetas, registro del proyecto, datos) de una versión a otra, y actualizadores de máquina que dejan al día cada terminal tras actualizar Arkana (apply, check)

---

## Skills

| Skill | Versión | Descripción |
|-------|---------|-------------|
| `apply` | 2 | Aplica las migraciones pendientes de Arkana (registro del proyecto con UUID, carpetas fijas, modelo de estados y componentes como lista de las tareas, `/.arkana/` en el `.gitignore`, `arkana-docs/` en `src/`, `md/` y `out/`, la plantilla `arkana-docs/.arkanaignore`…) en orden y, después, los actualizadores de la máquina (p. ej. la copia de la statusline en ~/.copilot y el registro de workspaces de usuario en ~/.arkana), de forma idempotente y con copia de seguridad. Siempre ensaya primero con --dry-run y pide confirmación; nunca hace commit ni push. Acepta --dry-run, --to N y --json. Also invoked explicitly as /arkana-evolve:apply |
| `check` | 15 | Diagnóstico de solo lectura de la evolución de Arkana - sello de layout del repo, migraciones aplicadas y pendientes, e integridad de lo ya aplicado. Avisa si el repo va por delante de esta instalación y lista los actualizadores de la máquina (p. ej. si la copia de la statusline de `~/.copilot` es distinta de la del plugin). Acepta --json. Also invoked explicitly as /arkana-evolve:check |

---

## Historial de cambios

| Versión | Cambios |
|---------|---------|
| 0.6.4 | Migracion 0011: las referencias de tareas y notas pasan a AT-NNN y AN-NNN, layout 11 |
| 0.6.3 | Migracion 0010 (plantilla arkana-docs/.arkanaignore, layout 10) y actualizador u002 (registro de workspaces de usuario), listados por check y ejecutados por apply |
| 0.6.2 | apply: apply: la descripcion recoge los componentes como lista, la plantilla .arkanaignore y el registro de usuario como actualizador |
| 0.6.1 | Migracion 0009: el componente de las tareas de arkana-todo pasa a ser una lista, layout 9 |
| 0.6.0 | Actualizadores de maquina (scripts/lib/updaters): apply los ejecuta tras las migraciones y check los lista; u001 deja al dia la copia de la statusline de usuario ejecutando arkana-statusline fix; sustituye al aviso de copia antigua |
| 0.5.14 | check y apply: avisan tambien si la copia de la statusline de usuario es anterior al despachador (falta dispatch.py), aunque su nucleo sea reciente |
| 0.5.13 | check: check: avisa tambien de la copia de la statusline anterior; tests de cobertura de la cadena de migraciones |
| 0.5.12 | apply: apply: la descripcion recoge todo lo que migra (tareas, .gitignore de .arkana, arkana-docs en src, md y out y registro de usuario) |
| 0.5.11 | Nucleo 1.11.1 vendorizado: el registro de workspaces conserva el nombre de una entrada existente |
| 0.5.10 | Migracion 0001: crea las carpetas finales de arkana-docs (src, md y out) con .gitkeep y no la carpeta contenedora |
| 0.5.9 | Migracion 0008: arkana-docs/ en src/, md/ y out/, layout 8 |
| 0.5.8 | apply mueve el registro de workspaces de ~/.arkana-workspaces.json a ~/.arkana/workspaces.json |
| 0.5.7 | apply: Migraciones 0006 (modelo de estados de arkana-todo) y 0007 (/.arkana/ en el .gitignore), layout 7, aviso de la copia de la statusline y bucle de apply que reevalua tras cada migracion |
| 0.5.6 | Nucleo 1.9.0 vendorizado: nombre-modulo compartido, resolucion por alias, carpeta o modulo y alias mostrados en mayusculas |
| 0.5.5 | Migración 0005 (layout 5, solo sello) y el sello recoge las migraciones intermedias sin cambios (núcleo 1.8.0) |
| 0.5.4 | check: Se añade allowed-tools limitado (Read, AskUserQuestion) y el sufijo de invocación en la descripción (C4 y C7 de skill-doctor) |
| 0.5.3 | apply: Se añade allowed-tools limitado (Read, AskUserQuestion) y el sufijo de invocación en la descripción (C4 y C7 de skill-doctor) |
| 0.5.2 | check: Se añade version al frontmatter del skill (modelo de versiones de p4cc) |
| 0.5.1 | apply: Se añade version al frontmatter del skill (modelo de versiones de p4cc) |
| 0.5.0 | Bootstrap: plugin registrado en catalog.json |
