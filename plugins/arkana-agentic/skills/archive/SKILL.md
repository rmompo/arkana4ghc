---
name: archive
description: "Archiva un plan de orquestación terminado en .arkana/arkana-agentic/data/archive/ (plan, tareas, informes, verificaciones y registro, sin logs ni instantáneas) y, con confirmación, integra, deja o descarta la rama del plan en cada repo. Also invoked explicitly as /arkana-agentic:archive"
allowed-tools: [ask_user]
version: 11
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-agentic:archive

> En los ejemplos, `agentic.sh <sub>` significa `bash <SKILL_DIR>/../../scripts/agentic.sh <sub>`. Usa siempre este mismo comando: **una sola orden por llamada, con la ruta sin comillas y sin `&&`, `;`, `cd` ni redirecciones** (las reglas de permiso solo reconocen esa forma).

1. `bash <SKILL_DIR>/../../scripts/agentic.sh status`: el plan debe estar `completado`, `detenido` o `fallido`.
2. **Ramas** (si el plan las creó): `bash <SKILL_DIR>/../../scripts/agentic.sh integrate review` (por repo: commits por tarea, `diff --stat` y avisos). Pregunta **por repo** (`ask_user`): *Integrar en la rama original (merge local, sin push)* · *Dejar la rama para revisar* · *Descartar la rama*. Con un plan `detenido` o `fallido`, no ofrezcas integrar. Ejecuta `bash <SKILL_DIR>/../../scripts/agentic.sh integrate merge --repo <r>` (o `keep` / `discard`; `--up-to <Tnnn>` solo con `merge`); no hace push.
3. Pregunta si archivar el plan (queda en local, en `.arkana/arkana-agentic/data/archive/`); si sí, `bash <SKILL_DIR>/../../scripts/agentic.sh archive`.
4. El archivo es **local** (`data/archive/<plan>/`, no se versiona ni se commitea; viaja solo con `arkana-workspace:export --include-data`).
