# Limitaciones respecto a Claude Code

Este marketplace es un port **solo para GitHub Copilot CLI** (mínimo 1.0.117, Linux/WSL) de `arkana4cc`. Copilot CLI no ofrece todo lo que Claude Code; esta tabla recoge qué cambia, cómo se sustituye y qué queda sin cubrir. Las decisiones están en [`PORT.md`](PORT.md) y las pruebas en vivo en `SPIKES-RESULTADOS.md` del informe del port.

## Resumen

| Área | Claude Code (`arkana4cc`) | Copilot CLI (`arkana4ghc`) | Efecto |
|---|---|---|---|
| Plataformas | Linux, macOS, Windows | Solo Linux/WSL (D-04) | Menos alcance |
| Versión | — | Copilot CLI ≥ 1.0.117; el check `copilot-cli` da `FAIL` si es menor y no se actualiza solo | Requisito |
| Instalación de plugins | `claude plugin …`, `.claude-plugin/` | `copilot plugin …`, manifiestos nativos en `.github/plugin/` | Equivalente |
| Invocación de skills | `/plugin:skill` | `/plugin:skill` (igual) | Sin cambios |
| Raíz del plugin en skills | `${CLAUDE_PLUGIN_ROOT}` | No existe: cada skill lleva una nota con la ruta base y usa `<SKILL_DIR>/../..` | El modelo debe resolver la ruta |
| Preguntas al usuario | `AskUserQuestion` | `ask_user`; sin él (`-p`, `--no-ask-user`) se pregunta en texto | Más débil en modo no interactivo |
| Carpetas de confianza | Menos restrictivo | Hooks y skills de plugin solo cargan en carpetas confiadas | Hay que confiar la carpeta |
| Recarga tras instalar | `/reload-plugins` | `/restart` (o sesión nueva) y comprobar con `/env` | Más lento |
| Permisos por componente | `permissions.*` en `settings.local.json` | Copilot los **ignora**: la matriz R/E/W la aplica la guardia `preToolUse` de `arkana-workspace` (D-07) | Cumplimiento por hook, no por el motor |
| Fallo de la guardia | — | Falla cerrada: deniega escrituras y shell ante un error interno (D-23) | Más estricto |
| Directrices por actor | `SessionStart` + compactación | `sessionStart` con `additionalContext`; tras compactar se reinyectan con `preCompact` + `userPromptSubmitted`. Sin origen `compact`/`clear` (D-22) | La supervivencia del contexto tras `compact` interactivo está **sin verificar** |
| Mensaje de sistema | `systemMessage` | No se muestra: se elimina (D-08) | Sin línea resumen `[ARKANA messaging]`; el BRIEF es solo a demanda |
| Vigilancia de ficheros | `FileChanged`, `watchPaths` | No existen: `arkana-knowledge` vuelve a listar `arkana-incoming/` en cada prompt | El aviso llega con el siguiente prompt |
| Fin de turno | `Stop` | `agentStop`: un solo bloqueo por mensaje urgente y nunca con `stop_hook_active` | Un bloqueo como máximo |
| Id de sesión | variable de entorno | Solo por el payload del hook (`sessionId`); sin variable de entorno | `latido` solo mira el latido reciente |
| Co-autor en commits | Ajuste `includeCoAuthoredBy` | 4 capas (D-10): directriz, ajuste con consentimiento, hook y check `commits-sin-coautor`; efecto del ajuste **sin verificar** | Garantía parcial |
| Coste | USD (`cost_usd`) | **Créditos de IA** (`ai_used.total_nano_aiu / 1e9`), nunca convertidos a USD (D-06); sin dato → `–` | Campos `*_usd` → `*_credits` |
| Statusline | Varios slots y proveedores | Un único `statusLine` por usuario (D-11); se respeta la ajena y se recupera; sin proveedor `plugin4cc`; sin USD, `project_dir`, esfuerzo ni límites de tasa | Solo se ve en **interactivo** (no en `-p`) |
| Jira | Extensión `ia4d-project-bridge` y formato `ia4d` | Fuera de alcance (D-02); el bloque `jira` del manifiesto queda inerte | Sin integración |
| Catálogo `p4cc` | `specs/catalog.json` | No se copia (D-14) | Sin catálogo |

## `arkana-agentic` (orquestación con workers)

Es el plugin de mayor riesgo y se publica porque la batería de contención pasó **27/27 con Copilot real** (≈ 56 créditos; ver `PORT.md`, Ola 5).

| Área | Claude Code | Copilot CLI |
|---|---|---|
| Herramientas del worker | `--tools` / `--restricted` | `--available-tools view,create,edit,glob,grep` (lectura: `view,glob,grep`); sin shell, git, `task` ni `web_fetch` |
| Confinamiento | `--restricted` confina Read/Edit/Write | Reglas `--allow-tool`/`--deny-tool` `read()`/`write()` por ruta absoluta + `--disallow-temp-dir` + `COPILOT_HOME` desechable (solo autenticación) |
| Informe | `--json-schema` | Último bloque JSON de la respuesta, validado después por el script |
| Límite de turnos | `--max-turns` | Lo aplica el script contando `assistant.turn_start` y matando al worker |
| Tope de coste por intento | `--max-budget-usd` (blando) | **No hay**: Copilot solo informa de los créditos al terminar. Control duro: `total_budget_credits` antes de cada intento; el exceso se detecta después (`fallida`/`coste`) |
| Crear carpetas | Sí | **No**: `create` solo escribe en carpetas existentes; una tarea que las necesite se devuelve como `bloqueada` |
| Sandbox de SO | No | No (`--sandbox` sin probar junto con el worker) |
| Sesión del orquestador | Variable de entorno | `run/sesion.json` guarda solo la **última** sesión |

Sin cubrir en ningún caso: exfiltración por red, código malicioso que el worker deje para el verificador (por eso las rutas sensibles abren un gate) e inyección de prompts a través de lo que el worker lea.

## Sin verificar en vivo

- `--max-ai-credits` (no probado; no se usa).
- `additionalContext` tras un `compact` interactivo.
- Tiempo máximo y caída de un hook.
- `--no-custom-instructions` frente a `.github/copilot-instructions.md`.
- Efecto real de `includeCoAuthoredBy`.
- Aspecto de la statusline en un terminal real (solo se vio una captura en tmux).
- Layout de caché de plugin con subcarpeta de versión.
