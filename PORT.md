# Port a GitHub Copilot CLI — estado

`arkana4ghc` es un fork independiente de `arkana4cc` solo para GitHub Copilot CLI (mínimo 1.0.117, Linux/WSL). Guía vinculante: `../INFORME-PORT-ARKANA4GHC.md` y `../DECISIONES-PENDIENTES.md` §5.

## Estado: Olas 0, 1 y 2 hechas y validadas en vivo

| Ola | Plugins | Estado |
|---|---|---|
| 0 | esqueleto, manifiestos, herramientas | hecha |
| 1 | `arkana-todo`, `arkana-note` | hecha |
| 2 | `arkana-workspace`, `arkana-evolve`, `arkana` | hecha; validada en vivo con Copilot 1.0.117 (S20) |
| 3 | `arkana-messaging`, `arkana-knowledge` | pendiente |
| 4 | `arkana-statusline` (incluye mover `u001` y las rutas `~/.claude/arkana-statusline` a `~/.copilot`) | pendiente |
| 5 | `arkana-agentic` (requiere autorización de gasto) | pendiente |

## Herramientas del port
- `scripts/transform-skills.py` (idempotente; `--check`): descriptions entrecomilladas (S1-bis), `${CLAUDE_PLUGIN_ROOT}` → `<SKILL_DIR>/../..` + nota inicial (D-18), `AskUserQuestion` → `ask_user` + respaldo (D-20).
- `scripts/transform-docs.py` (idempotente; `--check`): `${CLAUDE_PLUGIN_ROOT}` → `<RAÍZ_DEL_PLUGIN>`, `claude plugin` → `copilot plugin`, `.claude-plugin/` → `.github/plugin/` en Markdown. El resto de la documentación se adapta a mano.
- `scripts/transform-specs.py` (idempotente; `--check`): regenera la tabla de skills de `specs/<plugin>.md` desde los `SKILL.md` portados. Solo se ha aplicado a los plugins ya portados.
- `scripts/lint-port.py` (`--only skills,manifests,hooks`): YAML real, residuos Claude, nota de raíz, manifiestos, hooks camelCase y coherencia `arkana-plugin.json` ↔ `hooks.json` (solo en los plugins de `PORTED_HOOKS`; ampliar al portar cada ola). `run-all-tests.sh` lo ejecuta.
- `scripts/vendor-core.sh`: núcleo `lib/arkana_core` 1.15.0 (el esquema de contrato admite ya los eventos de hook de Copilot además de los de Claude, que desaparecerán al portar las olas 3–5).

## Ola 2: decisiones de diseño que hay que respetar
- **Sin ficheros de permisos.** Copilot ignora `permissions.*`; el modelo R/E/W (`lib/permissions.py`) lo aplica la guardia `preToolUse` (`lib/guard.py`). No existe `permissions.py apply`; `rew-grants` solo muestra la matriz y el estado de la guardia (`status`).
- **La guardia falla cerrada** (D-23) y rige también en los workers (`ARKANA_WORKER=1` solo apaga los hooks de contexto). "Plugin deshabilitado" solo cuenta si `enabledPlugins` es explícitamente `false`.
- **Directrices y aviso de layout** por `additionalContext` (`sessionStart`; reinyección con `preCompact` + `userPromptSubmitted`). El BRIEF es **a demanda** (skill `brief`, D-08).
- **Carpeta de confianza.** Los hooks y skills de plugin solo cargan en carpetas confiadas: documentado en los READMEs y skills de `install`/`rew-grants`; el doctor no lo comprueba (no se lee `config.json`).
- **Checks nuevos:** `copilot-cli` (≥ 1.0.117, FAIL si falta o es menor), `node-copilot` (Node ≥ 22), `commits-sin-coautor`. Sin checks `jira-*` (Jira fuera de alcance, D-02); el bloque `jira` del manifiesto y `config jira` quedan como piezas inertes por compatibilidad de esquema.
- **Exclusiones locales de git:** `.github/copilot/settings.local.json` y `ARKANA.local.md`. La migración `0002` sigue limpiando `CLAUDE.md`/`CLAUDE.local.md` porque Copilot también lee `CLAUDE.md`.
- **Instalador (`arkana`)**: el paso `permisos` pasó a `guardia` (solo lectura). La caché es `<COPILOT_HOME|~/.copilot>/installed-plugins/<marketplace>/<plugin>/`; `plugin_root` admite el layout directo y el de subcarpeta de versión (no verificado en vivo).
- **Sigue en Claude por diseño hasta la Ola 4:** `evolve/u001_statusline.py`, sus tests y las rutas `~/.claude/arkana-statusline` (las escribe todavía el plugin de statusline).

## Sigue siendo Claude Code
Hooks, costes USD y textos de `arkana-messaging`, `arkana-knowledge`, `arkana-statusline` y `arkana-agentic`; sus specs.

## Versión base de cada plugin (arkana4cc)
arkana 1.1.14 · arkana-workspace 6.2.43 · arkana-messaging 2.1.25 · arkana-statusline 1.4.3 · arkana-agentic 0.10.30 · arkana-knowledge 2.0.32 · arkana-todo 1.1.36 · arkana-note 1.1.16 · arkana-evolve 0.6.4

## Siguiente
Ola 3 (`arkana-messaging`, `arkana-knowledge`).
