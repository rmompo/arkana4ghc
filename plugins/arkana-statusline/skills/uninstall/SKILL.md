---
name: uninstall
description: "Retira el despachador de la statusline de Arkana - devuelve la `statusLine` de usuario al proveedor de mayor prioridad (o la quita si no hay) y borra la copia de ~/.copilot/arkana-statusline. Hazlo antes de desinstalar el plugin. Acepta --dry-run y --json. Also invoked explicitly as /arkana-statusline:uninstall"
allowed-tools: [ask_user]
version: 1
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-statusline:uninstall

```bash
python3 "<SKILL_DIR>/../../scripts/lib/ops.py" uninstall [--dry-run] [--json]
```

Si desinstalas el plugin sin hacerlo antes, el despachador seguiría ocupando la `statusLine` de usuario.

1. `--dry-run` y enseña qué statusline recuperará la persona usuaria (la de mayor prioridad entre los proveedores) o que se quedará sin ninguna.
2. Con su confirmación (`ask_user`), aplica. Hace copia de `settings.json` en `bak/` y solo toca su `statusLine`; las copias y las elecciones (`~/.arkana/statusline-copilot.json`) se conservan.
3. Dile que reinicie con `/restart` (o abra una sesión nueva).
