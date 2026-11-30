---
name: check
description: "Diagnóstico de solo lectura de la mensajería - almacén, plugin habilitado y latido reciente de los hooks. Nunca corrige; propone install o fix. Acepta --json. Also invoked explicitly as /arkana-messaging:check"
allowed-tools: []
version: 9
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.

# arkana-messaging:check

```bash
bash "<SKILL_DIR>/../../scripts/messaging.sh" check [--json]
```

Salida `ESTADO|ID|detalle` y `RESUMEN`. Comprueba: `almacen`, `plugin` (`WARN` solo si los ajustes de Copilot lo deshabilitan de forma explícita) y `latido` (los hooks han corrido: latido de este componente en los últimos 15 min; Copilot no da el id de sesión al proceso). `--all` y `--component` se aceptan por compatibilidad y no cambian nada.

## Pasos

1. Ejecútalo y resume en una línea si todo está `OK`.
2. Si el `latido` es `WARN` (los hooks no corren), propón al usuario `/arkana-messaging:install` y recargar los plugins. **Una sola vez por sesión**: no lo repitas en bucle.
3. Si hay otras advertencias, propón `/arkana-messaging:fix`.
