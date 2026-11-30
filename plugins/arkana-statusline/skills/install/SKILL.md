---
name: install
description: "Instala el despachador de la statusline de Arkana en ~/.copilot/arkana-statusline/ (statusline.sh, dispatch.py, statusline.py y arkana_core) y lo activa como `statusLine` de usuario; en ARKANA se ve la de Arkana y en otros sitios la que hubiera. Con Arkana instalada, Arkana gobierna las statuslines: ocupa el hueco y la statusLine ajena que hubiera pasa a ser un proveedor (copia de los ajustes en bak/). Acepta --dry-run y --json. Also invoked explicitly as /arkana-statusline:install"
allowed-tools: [ask_user]
version: 9
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-statusline:install

```bash
python3 "<SKILL_DIR>/../../scripts/lib/ops.py" install [--dry-run] [--json]
```

La statusline la ejecuta Copilot CLI como un comando de usuario, sin raíz de plugin: por eso se **copia** a `~/.copilot/arkana-statusline/` (el despachador, el renderizador y el núcleo `arkana_core`, que viajan juntos). Copilot admite una sola `statusLine` (la de usuario, en `~/.copilot/settings.json`; los ajustes de repo no pueden definirla), así que se instala un **despachador**: en cada render decide qué statusline se ve según la carpeta.

| Dónde estás | Qué se ve |
|---|---|
| carpeta de ARKANA | la de Arkana |
| componente gobernado por ARKANA | la de Arkana si la persona usuaria lo eligió; si no, la que ya tenga |
| cualquier otro sitio | la que ya tenga (nada, si no hay) |

«La que ya tenga» son los **proveedores** (`~/.arkana/statusline-copilot.json`, propio de Copilot): las demás statuslines, por prioridad.

**Control de la jerarquía.** Una statusline de un tercero que no conozca esta jerarquía puede volver a escribir la `statusLine` de usuario. Los hooks `sessionStart` y `userPromptSubmitted` lo detectan (Copilot no tiene `SessionStart(clear)`, así que se mira también en cada prompt) y recuperan el hueco: la que la pisó queda como proveedor y se recoloca el despachador (`/arkana-statusline:provider auto off` lo desactiva).

## Pasos

1. `--dry-run` primero y enseña qué cambiaría. Si ya hay otra `statusLine` de usuario (un script propio u otro plugin), díselo: con Arkana instalada **Arkana gobierna** y la actual **no se pierde**, pasa a ser un proveedor (se sigue viendo fuera de ARKANA y en los componentes que no elijan la de Arkana). No hace falta pedir permiso para ello; si la persona usuaria prefiere no cambiarla, que no instale este plugin. (`--replace` se acepta por compatibilidad y no hace nada distinto.)
2. Aplica. `statusLine` es lo **único** que se escribe a mano en `~/.copilot/settings.json` (atómico, con copia previa en `~/.copilot/arkana-statusline/bak/`); si ese fichero no es JSON plano (p. ej. lleva comentarios) **no se toca** y el resultado trae el fragmento exacto que hay que añadir a mano. Nunca se lee `config.json`. Si el plugin está deshabilitado, lo habilita con `copilot plugin enable arkana-statusline@arkana`. Termina con una prueba de humo.
3. Dile que reinicie con `/restart` (o abra una sesión nueva) y compruebe con `/env`. En un componente, la primera vez (en el primer prompt si `sessionStart` aún no ha corrido) se preguntará qué statusline ver (`/arkana-statusline:choose`).
