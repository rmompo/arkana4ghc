---
name: delete
description: "Borra un mensaje de forma lógica (queda la marca `deleted`, se ignora y viaja en sync y en export). Solo ARKANA o el componente que lo escribió. Pide confirmación. Acepta --dry-run y --json. Also invoked explicitly as /arkana-messaging:delete"
allowed-tools: [ask_user]
version: 10
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-messaging:delete

```bash
bash "<SKILL_DIR>/../../scripts/messaging.sh" delete <id> [--dry-run] [--json]
```

El borrado es **lógico**: el fichero se conserva con `estado: deleted` (y `estado_previo`), de modo que el borrado se propaga al importar un ZIP (la marca de borrado gana siempre). Es idempotente.

## Pasos

1. Muestra el mensaje (`query --detail <id>`, que no lo marca como leído; `get --detail <id>` sí) y pide confirmación con `ask_user` («Borrar» / «Cancelar»).
2. Ejecuta `delete <id>`. Un componente solo borra lo que escribió él; ARKANA borra cualquiera.
3. No hay «deshacer»: si se borró por error, hay que crear otro mensaje.
