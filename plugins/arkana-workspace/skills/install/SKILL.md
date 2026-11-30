---
name: install
description: "Primera puesta en marcha (repetible) de arkana-workspace - crea la disposición de .arkana (solo lo que falta) (manifiesto, local.json, tools.json, registro del workspace), comprueba la guardia de permisos de cada componente, comprueba las credenciales e instala la statusline. Interactiva, idempotente, con copia .bak y --dry-run. No lleva --component. Also invoked explicitly as /arkana-workspace:install"
allowed-tools: []
version: 19
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-workspace:install

Deja el workspace listo. **Todo es repetible**: lo que ya está bien no se toca. Pide confirmación antes de cada cambio y acepta `--dry-run` (ensayo) y `--json`.

## Pasos

1. **Disposición de `.arkana/`** (manifiesto, `local.json`, `tools.json`, registro en `~/.arkana/workspaces.json`; copia de seguridad previa; se niega si hay un plan activo):

   ```bash
   python3 "<SKILL_DIR>/../../scripts/lib/layout.py" init --dry-run
   python3 "<SKILL_DIR>/../../scripts/lib/layout.py" init
   ```
2. **Componentes**: `python3 "<SKILL_DIR>/../../scripts/lib/components.py" list`. Si falta alguno, `/arkana-workspace:component add`.
3. **Guardia de permisos** (modelo en `/arkana-workspace:rew-grants`): `permissions.py status`. No hay ficheros que generar: si algo falla, explica la causa (plugin o hooks desactivados, carpeta sin confianza).
4. **Credenciales**: `python3 "<SKILL_DIR>/../../scripts/lib/credentials.py" check`; si falta una clave que un componente referencia, indica `credentials.py set <CLAVE>` (valor por stdin) y `credentials.py wire-git <alias>`.
5. **Statusline:** `/arkana-statusline:install` (plugin propio).
6. **Semillas, `.gitignore` y convención de commits** de cada repo: `/arkana-messaging:install` y `/arkana-workspace:fix` (no hacen commit).
7. **Verificación**: `/arkana-workspace:check`. Avisa de que hay que **reiniciar** (`/restart` o una sesión nueva) y de que los hooks y las skills de los plugins **solo cargan en carpetas de confianza** de Copilot.

## Reglas

- Una confirmación por cambio. No toques otros ajustes de `settings.json`. No hagas commit ni push. Idempotente.
