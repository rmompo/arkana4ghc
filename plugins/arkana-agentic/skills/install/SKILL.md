---
name: install
description: "Primera puesta en marcha (repetible) de la orquestación - carpetas config/state/data y plugin habilitado (copilot plugin enable). No escribe nada en los repos (las reglas del orquestador las inyecta un hook). Acepta --dry-run. Also invoked explicitly as /arkana-agentic:install"
allowed-tools: [ask_user]
version: 16
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-agentic:install

```bash
bash <SKILL_DIR>/../../scripts/agentic.sh install [--dry-run] [--no-settings]
```

Hace: (1) crea `.arkana/arkana-agentic/{config,state,data}` (700); (2) si `~/.copilot/settings.json` lo tiene deshabilitado, lo habilita con `copilot plugin enable arkana-agentic@arkana` (no edita el JSON a mano); si el plugin no figura ahí (instalado a otro nivel o con `--plugin-dir`) no toca nada.

## Pasos

1. `--dry-run` primero y enseña qué cambiaría; pide confirmación (`ask_user`) antes de aplicar: puede modificar los ajustes de usuario.
2. Aplica y recuerda reiniciar la sesión (`/restart`): el hook `sessionStart` que inyecta las reglas del orquestador arranca con ella.
