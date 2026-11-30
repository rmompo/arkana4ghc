---
name: check
description: "Comprueba la salud de la orquestación de arkana-agentic - versión y flags de copilot, utilidades, directorio de ejecución (700), política válida, workers huérfanos, guard de arkana-workspace y reglas del orquestador (hook). Solo lectura y sin coste (con --deep ejecuta además la batería de contención con copilot real, unos créditos). Also invoked explicitly as /arkana-agentic:check"
allowed-tools: []
version: 12
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-agentic:check

> En los ejemplos, `agentic.sh <sub>` significa `bash <SKILL_DIR>/../../scripts/agentic.sh <sub>`. Usa siempre este mismo comando: **una sola orden por llamada, con la ruta sin comillas y sin `&&`, `;`, `cd` ni redirecciones** (las reglas de permiso solo reconocen esa forma).

Valida que el entorno puede orquestar con garantías. **No modifica nada.**

## Pasos

1. Ejecuta:

   ```bash
   bash <SKILL_DIR>/../../scripts/agentic.sh check
   ```

   Con `--deep` ejecuta también la batería de contención con `copilot` real. **Consume créditos de la cuenta de Copilot (decenas, con un tope de seguridad configurable en `ARKANA_CONTAINMENT_MAX_CREDITS`) y tarda varios minutos**: pide confirmación al usuario antes de usarlo.

   **`red-vpn` es un `WARN`, no un `FAIL`**: agentic solo edita y hace commits locales en la rama del plan (no hace `fetch`, `pull` ni `push`), así que sin VPN el trabajo sigue; `launch` también avisa y lanza. Con `--need-network` pasa a `FAIL` (úsalo antes de algo que sí necesite los remotos).

   Formato: `ESTADO|ID|detalle` (`OK`, `WARN`, `FAIL`) y al final `RESUMEN|n FAIL|n WARN`.

2. Presenta una tabla (comprobación · estado · detalle) con los `FAIL` primero y luego los `WARN`; agrupa las `OK` en una línea.

3. Para cada problema, indica la salida:

| ID | Si no está OK |
|---|---|
| `copilot-version`, `copilot-flags` | Actualiza Copilot CLI (`copilot update`); sin la versión mínima o sin los flags `--available-tools`, `--allow-tool`, `--deny-tool`, `--no-ask-user`, `--output-format`, `--no-custom-instructions`, `--disallow-temp-dir`, `--disable-builtin-mcps`, `--reasoning-effort`, `--no-auto-update`, `--log-level` y `--add-dir` no se puede garantizar la contención. **No se orquesta.** |
| `utilidades` | Instala lo que falte (`timeout`, `setsid`, `flock`, `python3`, `jq`, `git`, `sha256sum`). |
| `runtime-700` | `chmod 700` sobre el directorio de ejecución indicado. |
| `politica-valida` | Revisa `<arkana>/.arkana/arkana-agentic/config/politica.json` (`agentic.sh policy show`). |
| `worker-huerfano` | Ejecuta `agentic.sh fix` (si el worker sigue vivo, no lo mates sin que el usuario lo pida). |
| `adaptadores` | `WARN`: el verificador no encuentra una herramienta del tipo de componente (no hereda el `PATH` del shell): `/arkana-workspace:config tools --tool <nombre> --version <v> --path <ruta>`. |
| `guard-arkana` | Falta el plugin `arkana-workspace` o su hook `preToolUse` (el guard que impide al orquestador lanzar `copilot -p` y pide confirmación en las decisiones humanas): instálalo/actualízalo y reinicia la sesión. |
| `metadatos-ubicacion` | Informativo (dónde está `.arkana`). |
| `instrucciones` | Falta `templates/orquestador.md` o el hook `orchestrator.py` (las reglas del orquestador se inyectan por hook): reinstala el plugin. |
| `contencion` | Una aserción de contención ha fallado: **no orquestes** hasta resolverlo. |

## Reglas

- No ejecutes `copilot` directamente ni toques los JSON de estado a mano.
- Si hay algún `FAIL`, no inicies ni reanudes ningún plan.
