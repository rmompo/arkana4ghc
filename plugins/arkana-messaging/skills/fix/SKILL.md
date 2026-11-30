---
name: fix
description: "Corrige lo que check marca en la mensajería (almacén ausente, plugin deshabilitado). Interactivo. Acepta --dry-run y --json. Also invoked explicitly as /arkana-messaging:fix"
allowed-tools: [ask_user]
version: 11
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-messaging:fix

```bash
bash "<SKILL_DIR>/../../scripts/messaging.sh" fix [--dry-run] [--no-settings] [--json]
```

Aplica solo lo que `check` marca con `WARN` (lo que ya está `OK` no se toca). No escribe nada en los repos.

## Pasos

1. `check` y, si hay `WARN`, `fix --dry-run` para enseñar qué cambiaría.
2. Pide confirmación (`ask_user`) y aplica con `fix`.
3. Vuelve a ejecutar `check` y muestra el resultado.
