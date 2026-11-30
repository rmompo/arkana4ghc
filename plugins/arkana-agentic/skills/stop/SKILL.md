---
name: stop
description: "Para la orquestación - suave (la tarea en curso termina y el plan queda pausado), pausa y reanudación, o forzosa (mata al worker, cancela la tarea y detiene el plan). Obedece de inmediato. Also invoked explicitly as /arkana-agentic:stop"
allowed-tools: [ask_user]
version: 20
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-agentic:stop

> En los ejemplos, `agentic.sh <sub>` significa `bash <SKILL_DIR>/../../scripts/agentic.sh <sub>`. Usa siempre este mismo comando: **una sola orden por llamada, con la ruta sin comillas y sin `&&`, `;`, `cd` ni redirecciones** (las reglas de permiso solo reconocen esa forma).

Si el usuario pide parar, **hazlo al momento** sin discutir.

| Petición | Comando | Efecto |
|---|---|---|
| Parar sin perder la tarea en curso | `bash <SKILL_DIR>/../../scripts/agentic.sh stop` | La tarea actual termina; después el plan queda `pausado`. |
| Pausar | `bash <SKILL_DIR>/../../scripts/agentic.sh pause` | Igual que el anterior. |
| Reanudar | `bash <SKILL_DIR>/../../scripts/agentic.sh resume` | El plan vuelve a `en_ejecucion`. |
| Parar ya | `bash <SKILL_DIR>/../../scripts/agentic.sh stop --force` | SIGTERM al grupo del worker y SIGKILL a los 10 s; tarea `cancelada`; plan `detenido`. |

1. Si no queda claro cuál quiere, pregunta (`ask_user`): *Suave* · *Forzosa* · *Solo pausar*. Si dice «para ya», «mátalo» o similar, es forzosa.
2. Ejecuta el comando y confirma con `bash <SKILL_DIR>/../../scripts/agentic.sh status`.
3. Tras una parada forzosa, el repo puede tener cambios sin commitear de la tarea cancelada: indícaselo. La tarea queda `cancelada` (`fix` no la recupera) y `integrate keep` se niega con el repo sucio: ofrece `integrate discard` (descarta también lo no commiteado de la rama del plan) o, si quiere conservarlo, que lo revise y lo commitee a mano en esa rama.
