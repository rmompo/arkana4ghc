# Especificación del plugin: arkana-note

> **Estado:** `beta` | **Versión:** `1.1.17`

> **Port:** adaptado a GitHub Copilot CLI (ver `PORT.md`); la tabla de skills se genera con `scripts/transform-specs.py`.

---

## Descripción general

Notas de la persona usuaria en un workspace de Arkana: locales, sin red, con título, texto y componente (alias o * para todos); borrado lógico; salen en el BRIEF de la sesión (install, add, list, modify, delete)

---

## Skills

| Skill | Versión | Descripción |
|-------|---------|-------------|
| `add` | 2 | Añade una nota para la persona usuaria con título, texto y componente opcionales (alias, carpeta o módulo; * = todos). Acepta --dry-run y --json. Also invoked explicitly as /arkana-note:add |
| `check` | 6 | Valida las notas de solo lectura - campos obligatorios, ids únicos, estados, fechas y contador. Nunca corrige. Acepta --json. Also invoked explicitly as /arkana-note:check |
| `delete` | 15 | Borra una nota de forma lógica (queda con estado removed, se oculta de list y se conserva). Se recupera con modify --restore. Pide confirmación. Acepta --dry-run y --json. Also invoked explicitly as /arkana-note:delete |
| `fix` | 7 | Repara las notas - añade los campos que faltan y recalcula el contador de ids. No borra notas. Acepta --dry-run y --json. Also invoked explicitly as /arkana-note:fix |
| `install` | 1 | Primera puesta en marcha - crea el almacén de notas (.arkana/arkana-note/notes.json) si falta. Repetible. Acepta --dry-run y --json. Also invoked explicitly as /arkana-note:install |
| `list` | 17 | Consulta las notas en una tabla (identificador, componente, titulo, texto), las modificadas más recientemente primero; con --id muestra una nota entera; filtra por componente, texto o estado (active, removed, all). Solo lectura. Acepta --json. Also invoked explicitly as /arkana-note:list |
| `modify` | 16 | Cambia el título, el texto o el componente de una nota (* = todos), o restaura una borrada con --restore. Acepta --dry-run y --json. Also invoked explicitly as /arkana-note:modify |

---

## Historial de cambios

| Versión | Cambios |
|---------|---------|
| 1.1.17 | list: Referencias AT-NNN (tareas) y AN-NNN (notas): el id se acepta en cualquier forma, incluido el formato anterior |
| 1.1.16 | modify: Referencias AT-NNN (tareas) y AN-NNN (notas): el id se acepta en cualquier forma, incluido el formato anterior |
| 1.1.15 | delete: Referencias AT-NNN (tareas) y AN-NNN (notas): el id se acepta en cualquier forma, incluido el formato anterior |
| 1.1.14 | README: las notas salen todas en el BRIEF con el formato nuevo (id en mayusculas, sin recortar) |
| 1.1.13 | Nucleo 1.13.0 vendorizado: LAYOUT_KNOWN 10 |
| 1.1.12 | Nucleo 1.12.0 vendorizado: LAYOUT_KNOWN 9 |
| 1.1.11 | Nucleo 1.11.1 vendorizado: el registro de workspaces conserva el nombre de una entrada existente |
| 1.1.10 | Nucleo 1.11.0 vendorizado: LAYOUT_KNOWN 8 |
| 1.1.9 | Nucleo vendorizado: registro de workspaces en ~/.arkana/workspaces.json |
| 1.1.8 | Nucleo 1.10.0 vendorizado: LAYOUT_KNOWN 7 |
| 1.1.7 | fix: Se crea el skill fix |
| 1.1.6 | check: Se crea el skill check |
| 1.1.5 | delete: Se crea el skill delete |
| 1.1.4 | modify: Se crea el skill modify |
| 1.1.3 | list: Se crea el skill list |
| 1.1.2 | add: Se crea el skill add |
| 1.1.1 | install: Se crea el skill install |
| 1.1.0 | Bootstrap: plugin registrado en catalog.json |
