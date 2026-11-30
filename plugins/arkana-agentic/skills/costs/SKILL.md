---
name: costs
description: "Consulta los costes del libro de planes y sesiones - gasto de los workers por plan y tarea y coste real de las sesiones de Copilot (en créditos) - con filtros por plan, sesión, componente y fecha y agrupación por plan, sesión, componente o día. Solo lectura. Acepta --json. Also invoked explicitly as /arkana-agentic:costs"
allowed-tools: []
version: 14
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-agentic:costs

```bash
bash <SKILL_DIR>/../../scripts/agentic.sh costs [--plan <id>] [--session <id>] [--component <alias>] [--since AAAA-MM-DD] [--by plan|session|component|day] [--json]
```

Lee el libro (`.arkana/arkana-agentic/data/ledger/`, solo metadatos) y los planes en curso y archivados. Dos orígenes, que no se mezclan:

- **workers** (`plan-task`): los créditos que costaron los `copilot -p` de cada tarea e intento (salen del JSONL del worker: `session.usage_checkpoint`).
- **sesiones**: el **coste real** de cada sesión de Copilot en créditos: lo anota la statusline (única escritora) o, si no, lo lee el hook `sessionEnd` del `session.shutdown` de `session-state` (ahí salen también los tokens), que además anota duración, componente y plan. **Sin ese dato el coste queda vacío: nunca se estima**, y se indica «N sesiones sin coste».

## Pasos

1. Ejecuta con los filtros pedidos y presenta el total (workers + sesiones) y, con `--by`, la tabla agrupada.
2. Si hay sesiones sin coste, explica por qué (la statusline no estaba activa, o Copilot aún no había escrito el cierre de la sesión cuando corrió el hook) en una línea.
3. `costs --purge [--dry-run]` aplica la **retención** (`ledger_retention_days`, 90 por defecto: se conservan los totales y se purga el detalle por tarea, intento y tipo de token). Pide confirmación antes de purgar de verdad.
