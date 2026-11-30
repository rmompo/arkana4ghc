---
name: fix
description: "Corrige, de forma interactiva y paso a paso, lo que marcan los check de arkana-workspace en un componente - guardia de permisos (solo guía), exclusiones locales de git, .gitignore, .gitattributes, .env.example e identidad git. Pide confirmación en cada cambio y deja copia .bak. Also invoked explicitly as /arkana-workspace:fix"
allowed-tools: [ask_user]
version: 28
---

<!-- arkana-port:skill-root -->
> **Rutas:** `<SKILL_DIR>` es el directorio base de esta skill (el que Copilot indica al cargarla). La raíz del plugin es `<SKILL_DIR>/../..`. Sustituye `<SKILL_DIR>` por su ruta absoluta antes de ejecutar nada.
> **Preguntas:** usa la herramienta `ask_user`. Si no está disponible (`--no-ask-user`, `-p`), haz la pregunta en texto y espera la respuesta.

# arkana-workspace:fix

Aplica, **uno a uno y con confirmación**, las correcciones de los `FAIL`/`WARN` que detecta `scripts/checks/component.py` en el componente actual (o en `--component <alias>`).

## Pasos

1. Comprueba el componente (solo lectura):

   ```bash
   python3 "<SKILL_DIR>/../../scripts/checks/component.py" [--component <alias>] --no-network
   ```
   Si no hay `FAIL` ni `WARN`, dilo y termina. Con `--dry-run` en cada herramienta se ensaya sin escribir.

2. Para **cada** `FAIL`/`WARN` de la tabla, en este orden: explica en una frase qué es y qué vas a cambiar; pregunta con `ask_user` (aplicar / saltar / parar); si acepta, haz copia `<fichero>.bak` si existe, aplica el cambio y vuelve a comprobar ese ID.

3. Al final repite la comprobación y resume: corregido / saltado / pendiente.

## Arreglos por ID

| ID | Arreglo |
|---|---|
| `arkana-presente` | No se arregla aquí: hay que clonar el repo de Arkana en la carpeta del workspace |
| `permisos` | Solo informar y guiar: la guardia de permisos no está activa (`/arkana-workspace:rew-grants status` da la causa): activar el plugin (`copilot plugin enable arkana-workspace@arkana`) o los hooks (`disableAllHooks`) y abrir Copilot en una carpeta de confianza. No hay ficheros de permisos que generar |
| `gitignore-env` | Añadir al `.gitignore` lo que falte: `.env`, `.env.*`, `!.env.example`, `node_modules/` |
| `registro` | Falta el registro o el id: `/arkana-evolve:apply`. Si el registro llama de otro modo a este componente (lo renombró otra persona): `python3 "<SKILL_DIR>/../../scripts/lib/components.py" edit --alias <tuyo> --rename <el del registro>` (alinea manifiesto, `local.json` y datos locales) |
| `ignore-editor`, `ignore-arkana-local` | `python3 "<SKILL_DIR>/../../scripts/lib/excludes.py" apply --component <alias>` (`--dry-run` primero): añade `.github/copilot/settings.local.json` y `ARKANA.local.md` a `.git/info/exclude` (local, no versionado). **Nunca** los pongas en el `.gitignore` del repo |
| `gitattributes-eol` | Crear o ampliar `.gitattributes` con `* text=auto eol=lf` |
| `env-example` | Crear `.env.example` con los **nombres** de las variables del `.env` real (nunca los valores), vacíos o `<pegar-aquí>` |
| `env-versionado` | Si el proyecto declara `versioned_env` no es fallo (INFO): no hacer nada. Si no, explicar `git rm --cached <fichero>` y que hay que **rotar las credenciales**; ejecutarlo solo si el usuario lo confirma. Sin commit |
| `env-historial` | Solo informar: rotar credenciales y limpiar el historial (manual y delicado) |
| `git-identidad`, `anidado-<alias>` | `git config user.email <correo>` **a nivel de repo** y con confirmación; no tocar `~/.gitconfig` |
| `copilot-cli` (lo emite `check` como `tools:<ID>`) | Copilot CLI ausente o por debajo de 1.0.117: solo informar; que la persona lo actualice con `copilot update` (o lo instale). No lo instales tú |
| `commits-sin-coautor` | Hay commits recientes con `Co-authored-by: …Copilot…`. Solo informar: es historial y no se reescribe sin que la persona lo pida. Para lo futuro: `includeCoAuthoredBy: false` en los ajustes de Copilot (usuario o repo), el aviso de las directrices de commit y la guardia lo evitan |
| `husky-hooks` | `chmod +x` de los hooks listados |
| `rama`, `origin-accesible` | Solo informar (dependen del usuario o de la red/VPN) |
| `ref` | Solo informar: `HEAD` se movió de la versión fijada de un componente de referencia (volver al `ref`, o `component edit --mode work` si se va a trabajar ahí) |

Lo que no aparece en el check (los IDs de `checks_skip`, por defecto lo propio de un repo de trabajo en un componente `mode: reference`) **no se arregla**: `omitidos` es solo informativo.
| `carpeta`, `git-repo`, `arkana-escribible` | Solo informar (la carpeta, el `git init`/remoto y los permisos del sistema de ficheros los decide el usuario) |

## Reglas

- **Interactivo siempre:** nunca apliques varios cambios con una sola confirmación.
- No leas ni muestres valores de `.env`, tokens o credenciales.
- No hagas commit ni push. Idempotente: si ya está bien, no toques nada.
