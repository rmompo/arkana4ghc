---
name: provider
description: "Gestiona los proveedores de la statusline (las otras statuslines que se ven fuera de ARKANA o cuando no se elige la de Arkana) y la recuperación automática del hueco - list, add, remove y auto on|off. Un proveedor es un comando con prioridad (por defecto 30; gana el menor). Acepta --dry-run y --json. Also invoked explicitly as /arkana-statusline:provider"
allowed-tools: [ask_user]
version: 1
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-statusline:provider

```bash
python3 "<SKILL_DIR>/../../scripts/lib/ops.py" provider list [--json]
python3 "<SKILL_DIR>/../../scripts/lib/ops.py" provider add --id <id> --command "<comando>" [--priority N] [--dry-run]
python3 "<SKILL_DIR>/../../scripts/lib/ops.py" provider remove --id <id> [--dry-run]
python3 "<SKILL_DIR>/../../scripts/lib/ops.py" provider auto on|off [--dry-run]
```

La jerarquía de Arkana es **Arkana → otras**. Los proveedores son las «otras»: se ven en un componente cuando no se elige la de Arkana y fuera de ARKANA. Se capturan solos con `install` y cuando otra herramienta pisa la `statusLine` de usuario; con `add` se registra a mano una que no se capturó (p. ej. la que otra herramienta pisó antes de instalar Arkana).

1. `list` primero y enseña los proveedores y si la recuperación automática está activa.
2. `add`: confirma con la persona usuaria el comando (el mismo que tendría en `statusLine`, p. ej. `bash ~/mi-barra.sh`); la prioridad por defecto es 30 (gana la menor).
3. `auto off` desactiva la recuperación automática: si otra herramienta pisa el hueco, solo se avisa con `check`. Por defecto está activa.
