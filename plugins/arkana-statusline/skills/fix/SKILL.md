---
name: fix
description: "Reinstala la copia del despachador de la statusline si está desactualizada, activa `statusLine` si no hay ninguna y, si otra herramienta la pisó tras instalar Arkana, la recupera dejando a la otra como proveedor. Sin instalación previa no sustituye la de otro (eso es install). Con copia .bak. Acepta --dry-run y --json. Also invoked explicitly as /arkana-statusline:fix"
allowed-tools: [ask_user]
version: 8
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-statusline:fix

```bash
python3 "<SKILL_DIR>/../../scripts/lib/ops.py" fix [--dry-run] [--json]
```

1. `check`; si hay `WARN` de `copia` o `statusline` (sin ninguna activa), `fix --dry-run` y, con confirmación (`ask_user`), `fix`.
2. Si hay otra `statusLine` ajena y **ya había una instalación de Arkana**, `fix` recupera el hueco como los hooks: la ajena pasa a ser un proveedor y se recoloca el despachador (con copia en `bak/`). Si no había instalación previa, la deja como está y avisa; sustituirla es decisión del usuario (`install --replace`). Con `provider auto off`, `fix` tampoco la sustituye.
