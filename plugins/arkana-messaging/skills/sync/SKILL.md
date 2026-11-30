---
name: sync
description: "Reconstruye el índice local de mensajes, repara reconciliaciones cortadas y, con --reconcile, lista candidatos a reconciliar; con reconcile apply crea UN mensaje resumen que sustituye a los solapados. Acepta --dry-run y --json. Also invoked explicitly as /arkana-messaging:sync"
allowed-tools: [ask_user]
version: 16
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-messaging:sync

```bash
bash "<SKILL_DIR>/../../scripts/messaging.sh" sync [--reconcile] [--dry-run] [--json]
```

Reconstruye `state/index.json` desde los mensajes, lista ficheros ilegibles (`WARN`) y completa una reconciliación que se cortó a medias. Con `--reconcile` informa de cuántos grupos de mensajes abiertos comparten destinatario.

## Reconciliar (decide el modelo, confirma el usuario)

1. `reconcile candidates [--to <alias>] --json` da grupos `{para, mensajes[{id, tipo, de, asunto, cuerpo}]}` de mensajes **abiertos con el mismo destinatario**. El script solo elige candidatos.
2. **Tú decides cuáles se solapan** de verdad (mismo asunto o decisión repetida, información superada por otra posterior). Si no se solapan, no hagas nada.
3. Redacta **un** mensaje resumen que conserve todo lo accionable de los originales. Enséñalo y pide confirmación (`ask_user`).
4. `reconcile apply --origins "<id id ...>" --subject "<texto>" [--type notice|task|review|question (por defecto `notice`)] [--body-file f] [--instructions-file f] [--criteria-file f]` crea el resumen (guarda `origins`) y pasa los originales a `reconciled` (dejan de mostrarse). Una `task` resumen exige instrucciones y criterios. Admite `--dry-run`.

El resumen lo firma quien ejecuta el comando, así que **no puede ser uno de los destinatarios** de los originales (error): hazlo desde ARKANA o desde el remitente. Nunca reconcilies mensajes de destinatarios distintos ni ya cerrados.
