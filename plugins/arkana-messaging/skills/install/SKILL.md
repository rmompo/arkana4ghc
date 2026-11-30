---
name: install
description: "Primera puesta en marcha (repetible) de la mensajería - crea el almacén y, si los ajustes de Copilot lo tienen deshabilitado, habilita el plugin (copilot plugin enable). No escribe nada en los repos. Acepta --dry-run y --json. Also invoked explicitly as /arkana-messaging:install"
allowed-tools: [ask_user]
version: 13
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-messaging:install

```bash
bash "<SKILL_DIR>/../../scripts/messaging.sh" install [--dry-run] [--no-settings] [--json]
```

`--no-settings` no habilita el plugin (no ejecuta `copilot plugin enable`).

Hace: (1) crea `.arkana/arkana-messaging/state/messages/`; (2) solo si los ajustes de usuario de Copilot lo tienen deshabilitado de forma explícita, ejecuta `copilot plugin enable arkana-messaging@arkana` (los ajustes no se editan a mano). Las instrucciones de uso las inyecta el hook de sesión: **no se escribe ningún fichero en los repos**.

## Pasos

1. Ejecuta primero `--dry-run` y enseña qué cambiaría. Pide confirmación (`ask_user`) antes de aplicar: puede habilitar el plugin en los ajustes de usuario.
2. Aplica. Recuerda al usuario que hay que **reiniciar** (`/restart` o una sesión nueva) y comprobar con `/env` para que los hooks arranquen.
3. No hagas commit ni push.
