---
name: choose
description: "Elige qué statusline se ve al abrir Copilot CLI en un componente gobernado por ARKANA - la de Arkana, la que ya tenga configurada (proveedores) o volver a preguntar. En la carpeta de ARKANA siempre se ve la de Arkana. Acepta --dry-run, --home y --json. Also invoked explicitly as /arkana-statusline:choose"
allowed-tools: [ask_user]
version: 1
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-statusline:choose

```bash
python3 "<SKILL_DIR>/../../scripts/lib/ops.py" choose --component <alias> --use arkana|other|ask [--home DIR] [--dry-run] [--json]
```

Los hooks `sessionStart`/`userPromptSubmitted` te piden esta pregunta la primera vez (una vez por sesión) que se abre Copilot CLI en un componente sin elección. Si no te dieron ya la respuesta:

1. Pregunta (`ask_user`): **Arkana** (ver la statusline de Arkana en ese componente) u **otra** (la que ya tenga configurada).
2. Guarda: `--use arkana` o `--use other`. La elección es **por persona y por componente** (`~/.arkana/statusline-copilot.json`), no se versiona.
3. Para cambiarla más adelante, `--use arkana` o `--use other`; `--use ask` borra la elección y se volverá a preguntar.

Se aplica en el siguiente render, sin reiniciar. No vale para la carpeta de ARKANA (siempre la de Arkana).
