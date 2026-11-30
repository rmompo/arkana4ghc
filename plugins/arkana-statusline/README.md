# arkana-statusline

Barra de estado de GitHub Copilot CLI para Arkana. Muestra **en dos líneas** ARKANA y cada componente del proyecto (el workspace es ARKANA más el proyecto) con su estado git, el plan activo de `arkana-agentic`, los créditos de IA (del plan y de la sesión), el modelo y el uso del contexto. Es **solo para workspaces de Arkana**: un despachador de usuario decide en cada render qué statusline se ve según la carpeta (ver [Qué statusline se ve](#qué-statusline-se-ve)). Se adapta al ancho del terminal.

```
ØARKANA@~/devbox/projects/personal/arkana:◌13✚113●84⇡2⇣3 | [▶] 002/007 api@P2611030652-ysov:T002 Añadir el perfil | P0.40 S1.23 claude-sonnet-5.5 m C61
app@develop:✓⇣? api@develop:◌1 app-web@develop:✓⇣? app-ui@develop:●2⇣5
```

Visión de conjunto de los plugins de Arkana: [`../README.md`](../README.md).

## Contenido

1. [Cómo encaja con los demás plugins](#cómo-encaja-con-los-demás-plugins)
2. [Qué statusline se ve](#qué-statusline-se-ve)
3. [Formato](#formato)
4. [Skills (referencia)](#skills-referencia): [`install`](#arkana-statuslineinstall), [`check`](#arkana-statuslinecheck), [`fix`](#arkana-statuslinefix), [`choose`](#arkana-statuslinechoose), [`uninstall`](#arkana-statuslineuninstall), [`provider`](#arkana-statuslineprovider), [`refresh`](#arkana-statuslinerefresh)
5. [Coste real de la sesión](#coste-real-de-la-sesión)
6. [Variables de entorno](#variables-de-entorno)
7. [Instalación](#instalación)
8. [Pruebas y desarrollo](#pruebas-y-desarrollo)

## Cómo encaja con los demás plugins

| Plugin | Relación |
|---|---|
| `arkana-workspace` | De su **manifiesto** (`core/workspace.json`) salen los componentes, su **orden** (ARKANA primero, después los del manifiesto), el **alias** que se muestra de cada uno (**siempre en MAYÚSCULAS**: `ARKANA`, `WEBAPP`…, para distinguirlo de la carpeta y del nombre-módulo, que van en minúsculas) y la marca `statusline` (ver «Qué componentes se muestran»). Localiza el repo de Arkana con `$ARKANA_HOME` o subiendo desde el directorio del proyecto. `/arkana-workspace:sync` hace lo mismo que `/arkana-statusline:refresh` (ambos dejan `⇣` al día). |
| `arkana-agentic` | **Lee** el plan: la statusline pinta `run/linea.json`, que el motor reescribe en cada transición (aquí no se calcula nada del plan). A la inversa, la statusline es la **única escritora del coste real de la sesión**, que los hooks de `arkana-agentic` leen para su libro de sesiones (`/arkana-agentic:costs`). Ver [Coste real de la sesión](#coste-real-de-la-sesión). |
| `arkana-messaging` | **Sin relación directa**: ni la statusline lee ni escribe nada de la mensajería, ni la mensajería de la statusline (no hay referencias en su código ni en sus hooks). |
| `arkana-knowledge` | Sin relación. |
| `arkana-todo` | Sin relación. |

`arkana-plugin.json` no declara dependencias: el plugin es autónomo y lleva su propia copia del núcleo `arkana_core` (necesaria porque la statusline la ejecuta Copilot CLI como comando de usuario, sin raíz de plugin).

## Qué statusline se ve

Copilot CLI admite **una** `statusLine`, y solo la de **usuario** (`~/.copilot/settings.json`, o `$COPILOT_HOME/settings.json`): los ajustes de repo no pueden definirla y `copilot config` tampoco. Arkana la ocupa con un **despachador** (`statusline.sh` → `dispatch.py`) que, en cada render, mira la carpeta en la que estás (`workspace.current_dir` de la entrada) y decide:

| Dónde estás | Qué se ve |
|---|---|
| La carpeta de **ARKANA** (el orquestador) | La statusline de Arkana. Siempre, sin preguntar. |
| Un **componente** gobernado por ARKANA (está en su manifiesto) | La de Arkana si la persona usuaria lo eligió para ese componente; si no (sin elegir o «otra»), la de los proveedores. |
| Cualquier otro sitio | La de los proveedores; si no hay ninguno, **nada**. |

Orden de preferencia: **Arkana → otras** (por prioridad). En ARKANA y en sus componentes la de Arkana se **ejecuta siempre** (es la única escritora del coste real de la sesión) y solo se muestra cuando toca.

**Elección por componente.** La primera vez que se abre Copilot CLI en un componente sin elección, el hook `sessionStart` (o, si aún no ha corrido, `userPromptSubmitted`, porque en interactivo `sessionStart` es perezoso) pide al modelo que pregunte con `ask_user` («¿la de Arkana o la que ya tienes?») **una sola vez por sesión** y la respuesta se guarda con [`/arkana-statusline:choose`](#arkana-statuslinechoose). Es **por persona y por componente** y no se versiona (`~/.arkana/statusline-copilot.json`, un fichero propio del port: no se mezcla con el de `arkana4cc`); se aplica en el siguiente render, sin reiniciar. Si nadie contesta, se sigue viendo la de los proveedores.

**Proveedores.** Son las otras statuslines, registradas en `~/.arkana/statusline-copilot.json`:

```json
{"version": 1,
 "providers": [{"id": "other-fa82e18d", "command": "bash ~/mi-barra.sh", "priority": 30}],
 "components": {"/ruta/a/arkana|app": "arkana"}}
```

`install` registra como proveedor la `statusLine` de usuario que hubiera con el id `other-<hash del comando>` y prioridad 30, de modo que varias herramientas **conviven** sin sustituirse (el port no tiene proveedor especial de plugin4cc: D-14). Gana el de **menor prioridad**; si un proveedor falla (código ≠ 0 o sin salida), se prueba el siguiente. Se gestionan a mano con [`/arkana-statusline:provider`](#arkana-statuslineprovider).

**Control de la jerarquía frente a terceros.** Una statusline que no conozca esta jerarquía (y se autoinstale) puede volver a escribir la `statusLine` de usuario. Mientras Arkana haya ocupado el hueco, los hooks `sessionStart` y `userPromptSubmitted` lo detectan y **lo recuperan** (Copilot no tiene `SessionStart(clear)`, y `sessionStart` es perezoso: por eso se mira también en cada prompt): la que la pisó queda como proveedor (con su id por comando), se recoloca el despachador (con copia en `bak/`) y se avisa al modelo con `additionalContext` (Copilot no tiene `systemMessage`). `/arkana-statusline:fix` hace lo mismo. Si no hay instalación previa de Arkana (solo se copiaron los ficheros) o se ejecutó `provider auto off`, no se toca nada y `check` avisa.

**Contrato para otros plugins de statusline.** El despachador ocupa la `statusLine` de usuario, así que un plugin que **se autoinstala** en `~/.copilot/settings.json` no debe sobrescribirla: si ve `arkana-statusline/statusline.sh` en ella, debe **registrarse como proveedor** (añadir su entrada a `providers` con su `id`, su `command` y su `priority`, sin duplicarla) en lugar de escribir `statusLine`. Si no la ve, se instala como siempre. `check` avisa (`WARN|statusline`) si otro plugin la pisó y `fix` (o `install`) lo deja en orden.

## Formato

### Estructura

```
Línea 1:  ØARKANA@directorio:indicadores | [estado] descripción del plan | P S créditos  modelo (esfuerzo)  C uso      [ REQUIRED /arkana-evolve:apply ]
Línea 2:  componente componente componente …
(línea extra, solo si procede)  ⚠ workspace no cargado: …
```

- **Línea 1.** El componente ARKANA, seguido de las secciones del plan, los créditos, el modelo y el uso. En lugar de la rama, ARKANA muestra el **directorio de trabajo** de la sesión (`workspace.current_dir`, con el home como `~`): `ØARKANA@~/devbox/projects/personal/arkana:✓`. Si la línea no cabe, **primero cede la descripción del plan** y después la ruta se acorta con `…`: se sustituyen niveles del más alto al más bajo, uno a uno, sin tocar nunca el último (`~/…/projects/personal/arkana` → `~/…/…/personal/arkana` → `~/…/…/…/arkana`) y, si ni así cabe, los niveles ocultos se juntan (`~/… …/arkana`). Los indicadores (`◌ ✚ ● ⇡ ⇣`, `✓`) siguen siendo los del repo de ARKANA, y los demás componentes de la línea 2 conservan su rama.
- **Línea 2.** Los demás componentes, en el orden del manifiesto. Si no caben, pasan a más líneas (ver «Ancho estrecho»). Si no hay más componentes, no hay segunda línea.
- **Fuera de un workspace** (sin ARKANA localizable) solo hay **una pieza**: el directorio de trabajo, mostrado con su nombre de carpeta como alias y como componente actual; la statusline es una sola línea (más plan, créditos, modelo y uso).
- **Separadores.** En la línea 1 hay dos barras ` | ` en **azul oscuro** (tras ARKANA y tras el plan); los créditos, el modelo y el uso van separados por un espacio. Los componentes de la línea 2 van separados por un espacio.
- **Marca `REQUIRED /arkana-evolve:apply`.** Si el layout del repo de ARKANA (`arkana-project.json`) es anterior al que conoce esta versión, faltan migraciones: la línea 1 lleva, **todo a la derecha**, la marca ` REQUIRED /arkana-evolve:apply ` en **rojo brillante inverso**. Para hacerle sitio cede primero la descripción del plan; si lo que nunca se recorta ya llena la línea, la marca va sola, alineada a la derecha, en la línea siguiente. Desaparece al ejecutar `/arkana-evolve:apply`. Un repo por delante de esta versión (layout superior) no la muestra: es otro caso (actualizar el plugin).
- Las secciones sin dato se omiten: sin modelo no hay bloque de modelo; el porcentaje de contexto (`C`) que Copilot no envíe no se pinta. Copilot **no manda** límites de uso (ventana de 5 h ni semana), así que no hay bloques `S`/`W`; el uso se limita a `C`.

### Un componente: `ALIAS@rama:indicadores`

| Parte | Color |
|---|---|
| `ALIAS` del componente actual (el del directorio de trabajo) | **naranja brillante**, negrita |
| `ALIAS` de los demás | **naranja** |
| `@` y `:` | **rojo** |
| nombre de la rama | **gris brillante** si es el componente actual, **gris** si no |
| indicador `◌` | en **inverso** (texto negro sobre **rojo**) |
| indicadores `✚ ● ⇡ ⇣N` | en inverso, sobre **amarillo** |
| indicador `⇣?` | en inverso, sobre **cian** |
| indicador `✓` | en inverso, sobre **verde** |

Cada indicador lleva su símbolo y su cantidad dentro del mismo bloque (`◌353`, `⇣?`) y los bloques van **pegados, sin espacios** (`◌353●6⇣?`): el fondo de color ya los separa. Si no hay indicadores, se muestra solo `ALIAS@rama`.

| Indicador | Significado | Origen |
|---|---|---|
| `◌N` | N ficheros sin seguimiento (`-uall`: uno por fichero) | git local |
| `✚N` | N ficheros con cambios preparados (staged) | git local |
| `●N` | N ficheros modificados sin preparar (los conflictos sin resolver cuentan aquí) | git local |
| `⇡N` | N commits locales sin subir | git local; necesita rama remota |
| `⇣N` | N commits por bajar | **remoto**; necesita rama remota y `fetch` reciente |
| `⇣?` | hay rama remota pero no se sabe cuántos hay por bajar | el último `fetch` es de hace 30 min o más, o no existe |
| `✓` | local limpio: ni `◌`, ni `✚`, ni `●`, ni `⇡` | git local |
| ` —` | tras el alias (`app —`): la carpeta no existe o no es un repo git | |

Solo se muestran los indicadores distintos de cero y siempre en este orden: `◌ ✚ ● ⇡ ✓ ⇣`. `✓` no excluye a `⇣`.

**Cuándo se conoce `⇣`.** Todo lo demás se calcula en cada refresco con `git status` local (sin red, `--no-optional-locks`, tope de 4 s por repo, hasta 8 repos en paralelo). `⇣` es lo único que depende del remoto: se muestra como número si `FETCH_HEAD` del componente (se resuelven worktrees y submódulos) es **más reciente de 30 minutos**; si no, se pinta `⇣?` en su mismo hueco. Sin rama remota configurada no hay `⇡` ni `⇣`. Para actualizarlo, `/arkana-statusline:refresh` (o `/arkana-workspace:sync`).

### Qué componentes se muestran

La Ø (amarillo brillante, siempre) abre la línea 1, delante de ARKANA. ARKANA siempre, más los componentes del manifiesto con `statusline: true` (un componente oculto se ve mientras estás dentro de él, para que la barra siempre te ubique; con `watch: false` no cuentan sus cambios ◌ ✚ ● ni ⇣; un componente `mode: reference` está oculto por defecto, y si se muestra, con `HEAD` en su `ref` aparece el nombre del `ref` y, si `HEAD ≠ ref`, el marcador `≠ref`, aunque no se vigile); si un componente no tiene la marca, se muestra salvo que sea de tipo `docs`. Con `statusline: false` se oculta. La marca se fija con `/arkana-workspace:component edit --alias <alias> --statusline` (o `--no-statusline`). El **orden** en la barra es el de `components` en el manifiesto, con ARKANA siempre primero.

### Plan activo (`arkana-agentic`)

Sección `[estado] descripción`. El símbolo entre corchetes va **en inverso** (texto negro sobre el color de su estado); el resto del texto, en gris, fuera del bloque.

```
[▶] 002/007 (✗1) api@P2611030652-ysov:T002 Añadir el perfil
[■] sin plan activo
```

| Símbolo | Color | Cuándo | Descripción mostrada |
|---|---|---|---|
| `▶` | verde | plan en ejecución con un worker vivo | asunto corto de la tarea (o `tarea en curso`) |
| `▶` | verde | en ejecución, sin worker y de menos de 10 min | `el orquestador decide el siguiente paso` |
| `✗` | rojo | en ejecución y el proceso del worker ya no existe | `worker interrumpido: ejecuta /arkana-agentic:fix` |
| `✗` | rojo | en ejecución, sin worker y 10 min o más sin actividad | `sin actividad desde hace N min` |
| `?` | cian | esperando tu respuesta (gate) | `asunto (esperando tu respuesta: <gate>)` |
| `‖` | amarillo | pausado | `pausado` |
| `✓` | verde | completado | `plan completado` |
| `■` | rojo | detenido | `plan detenido` |
| `✗` | rojo | fallido | `plan fallido` |
| `■` | gris | sin plan | `sin plan activo` |

Detalles:

- `002/007` es la tarea actual (o las hechas) sobre el total; `(✗N)` indica N tareas omitidas. Con tarea, el identificador es `repo@plan:tarea` (repo en amarillo brillante, `@` y `:` en rojo brillante, plan y tarea en azul brillante); sin tarea, solo el id del plan.
- Los estados terminales (`completado`, `detenido`, `fallido`) se ocultan pasados **30 min**.
- El plan se muestra **solo en la sesión de Copilot que lo gobierna**: si `session_id` de `linea.json` no coincide con el de la sesión actual, se ve `sin plan activo`.
- La fuente es `.arkana/arkana-agentic/state/run/linea.json` (o `.arkana/arkana-agentic/run/linea.json`).

### Créditos, modelo y uso

| Sección | Ejemplo | Color | Fuente |
|---|---|---|---|
| Créditos de IA | `P0.40 S1.23` | rojo oscuro, sin fondo | `P`: gasto del plan (`gasto_credits` de `linea.json`); `S`: coste de la sesión (`ai_used.total_nano_aiu` de Copilot ÷ 10⁹). Dos decimales, **en créditos de IA, nunca convertidos a dólares**; `–` si no hay dato (nunca un 0 inventado) |
| Modelo | `claude-sonnet-5.5 m` | magenta, sin fondo | `model.display_name`, que Copilot manda como `claude-sonnet-5.5 · medium`: se separa el nombre y el esfuerzo, y este se pinta como una letra: `l` low · `m` medium · `h` high · `H` xhigh · `M` max. Un nivel desconocido se muestra en texto entre paréntesis (`(nivel)`) |
| Uso | `C61` | color del texto por tramo, sin fondo | `C` contexto (`context_window.used_percentage`) |

Tramos del uso (valor redondeado): **0–40 verde, 41–75 amarillo, 76–100 rojo brillante**.

### Ancho estrecho

El ancho útil es el del terminal menos 5 columnas (se reservan unas 4 a la derecha, más 1 de holgura). El ancho sale de `$COLUMNS` o, si no, del terminal (stderr, stdout, stdin, `/dev/tty`); por defecto, 120.

`fit_line1` (función pura) ajusta los componentes de la línea 2 en este orden, parando en cuanto caben:

1. se acortan con `…` las **ramas** de los componentes que no son el actual (a 8, a 5 caracteres);
2. se acortan los **alias** de los demás (a 4, luego a 3);
3. los componentes pasan a **más líneas**, empaquetados por orden.

**Nunca se recortan**: los contadores de los indicadores, ARKANA, el componente actual ni el plan, los créditos, el modelo y el uso. En la línea 1 solo cede la **descripción del plan** (se acorta con `…` y, si quedan menos de 6 caracteres, se omite); a anchos muy estrechos la línea 1 puede pasarse de ancho.

### Aviso `⚠ workspace no cargado: …`

Si el manifiesto no se puede leer o validar, no hay componentes que mostrar: la statusline lo dice en una línea extra (en amarillo brillante) en vez de degradar en silencio, y sigue mostrando una sola pieza (el directorio actual) con plan, créditos, modelo y uso:

```
⚠ workspace no cargado: <motivo> (¿copia de la statusline desactualizada? /arkana-statusline:fix)
```

La causa típica es una copia instalada desactualizada del núcleo `arkana_core` (esquema o formato del manifiesto más nuevos que la copia). Se arregla con `/arkana-statusline:fix`. El motivo se acorta a 110 caracteres.

Ante cualquier excepción inesperada la statusline imprime `arkana-statusline: <TipoDeError>` y termina con código 0: nunca rompe la sesión.

## Skills (referencia)

Los skills están en `skills/`. `install`, `check`, `fix`, `choose`, `uninstall` y `provider` ejecutan `scripts/lib/ops.py <subcomando>`; `refresh`, `scripts/lib/refresh.py`.

| Skill | Escribe | Red | Para qué |
|---|---|---|---|
| `install` | `~/.copilot/arkana-statusline/`, `statusLine` de `~/.copilot/settings.json`, `~/.arkana/statusline-copilot.json` | no | Instala o actualiza la copia del despachador y activa `statusLine`; la ajena pasa a proveedor |
| `check` | nada | no | Diagnóstico de solo lectura |
| `fix` | igual que `install` (sin tomar el hueco si Arkana nunca lo ocupó) | no | Repara copia desactualizada o `statusLine` ausente |
| `choose` | `~/.arkana/statusline-copilot.json` | no | Qué se ve en un componente: Arkana, la que haya o volver a preguntar |
| `uninstall` | `statusLine` de `~/.copilot/settings.json`, `~/.copilot/arkana-statusline/` | no | Devuelve la `statusLine` al proveedor y borra la copia |
| `provider` | `~/.arkana/statusline-copilot.json` | no | Lista, añade o quita proveedores; activa o desactiva la recuperación automática |
| `refresh` | solo referencias remotas de git (`git fetch`) | sí | Deja `⇣` al día |

**Salida común.** Una línea por comprobación `ESTADO|ID|detalle` (estados `OK`, `WARN`, `FAIL`, `INFO`, `DRY`) y al final `RESUMEN|n FAIL|n WARN`. Con `--json`: `{"plugin","skill","status","items":[{"id","status","detail","component"}],"summary":{"fail","warn","ok","info","dry"}}`. Códigos de salida: **0** sin fallos (los `WARN` no cuentan), **1** hay algún `FAIL`, **2** uso incorrecto (argumento desconocido o falta el subcomando; `-h` sale con 0), **3** precondición no cumplida (solo `refresh`, ver abajo).

### `/arkana-statusline:install`

**Para qué.** Instala la statusline en la máquina del usuario y la activa. Es el primer paso y también el modo de actualizarla tras cambiar el plugin. Funciona también fuera de un workspace.

**Cuándo.** Una vez por máquina y después de cada actualización del plugin; la `statusLine` ajena que hubiera no se pierde: pasa a ser un proveedor.

**Orden exacta.**

```bash
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" install [--dry-run] [--json]
```

| Parámetro | Valores / por defecto | Efecto |
|---|---|---|
| `--replace` | opcional; se acepta por compatibilidad | Ya no hace falta: con Arkana instalada, `install` ocupa la `statusLine` de usuario y la que **no es de Arkana** (un script propio u otro plugin) pasa a ser un **proveedor** y se sigue viendo fuera de ARKANA. Hace copia previa de los ajustes. |
| `--dry-run` | opcional; por defecto no | No escribe nada: cada cambio se informa como `DRY` y no se ejecuta la prueba de humo. |
| `--json` | opcional; por defecto texto | Salida en JSON. |

Cualquier otro argumento termina con código 2.

**Qué hace.**

1. Compara por SHA-256 cada fichero instalado con su fuente: `statusline.sh`, `dispatch.py`, `statusline.py` y todo `arkana_core/` (sin `tests` ni `__pycache__`). Si **alguno** difiere o falta, copia el conjunto completo a `~/.copilot/arkana-statusline/` (o `$COPILOT_HOME/arkana-statusline/`) y deja `statusline.sh` ejecutable (`0755`). Si todo está igual: `OK|copia|copia al día`.
2. Activa `statusLine` en `~/.copilot/settings.json` como `{"type": "command", "command": "bash ~/.copilot/arkana-statusline/statusline.sh", "refreshInterval": 5}` (`refreshInterval` en segundos: sin él, Copilot solo refresca por eventos; con `$COPILOT_HOME` el comando lleva la ruta absoluta). **Es lo único que se escribe a mano en ese fichero** (nunca se toca `config.json`):
   - si el fichero **no es JSON plano** (lleva comentarios, o no es un objeto), **no se modifica**: `install` y `fix` terminan con `FAIL` y muestran el fragmento exacto que hay que añadir a mano (D-11);
   - si ya es la de Arkana: `OK` sin cambios;
   - si no hay ninguna: la activa;
   - si hay otra: la registra antes como proveedor (`OK|proveedor`, en `~/.arkana/statusline.json`) y la sustituye: con Arkana instalada, Arkana gobierna.
3. No edita `enabledPlugins`: solo si el plugin está **explícitamente deshabilitado** ejecuta `copilot plugin enable arkana-statusline@arkana`.
4. Si cambia `settings.json` y ya existía, deja antes una **copia de seguridad** en `~/.copilot/arkana-statusline/bak/settings.json.<AAAAMMDDTHHMMSS>`; la escritura es atómica (el fichero queda con modo 0600). Informa `INFO|recarga`: reinicia con `/restart` (o abre una sesión nueva) y comprueba con `/env`.
5. **Prueba de humo** (no en `--dry-run`): ejecuta `statusline.py` (el renderizador) y `statusline.sh` (el despachador) con una entrada JSON mínima (`COLUMNS=120`, tope de 10 s). Pasa si ambos terminan con código 0, el renderizador imprime **al menos una línea** y no contiene `arkana-statusline:` (el mensaje de error interno). Detalle: `N líneas, rc 0`; si falla, `WARN|humo|prueba de humo fallida (…)`.

**Ejemplos.**

```
$ /arkana-statusline:install --dry-run
DRY|copia|16 ficheros se copiarían a ~/.copilot/arkana-statusline
DRY|proveedor|la statusLine anterior queda como proveedor «other-fa82e18d» (prioridad 30) en ~/.arkana/statusline-copilot.json
DRY|statusline|sustituye la statusLine anterior (copia de los ajustes en ~/.copilot/arkana-statusline/bak/)
RESUMEN|0 FAIL|0 WARN

$ /arkana-statusline:install
OK|copia|16 ficheros copiados a ~/.copilot/arkana-statusline
OK|proveedor|la statusLine anterior queda como proveedor «other-fa82e18d» (prioridad 30) en ~/.arkana/statusline-copilot.json
OK|statusline|sustituye la statusLine anterior (copia de los ajustes en ~/.copilot/arkana-statusline/bak/)
INFO|recarga|reinicia con /restart (o abre una sesión nueva) y comprueba con /env
OK|humo|1 líneas, rc 0/0
RESUMEN|0 FAIL|0 WARN
```

(Los ejemplos son ilustrativos: el número de ficheros y de líneas depende de la versión y del entorno.) **Regla del skill:** hacer siempre `--dry-run` primero y enseñar qué cambiaría; si hay una `statusLine` ajena, decir que pasa a ser un proveedor (no se pierde): con Arkana instalada, Arkana gobierna las statuslines y su jerarquía. No usar a la vez otro plugin de statusline con autoinstalación (`check` los detecta).

### `/arkana-statusline:check`

**Para qué.** Diagnóstico de **solo lectura**. Nunca corrige.

**Cuándo.** Tras instalar, si la barra no aparece o sale `⚠ workspace no cargado`, y tras actualizar el plugin.

**Orden exacta.**

```bash
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" check [--json]
```

| Parámetro | Valores / por defecto | Efecto |
|---|---|---|
| `--json` | opcional; por defecto texto | Salida en JSON. |

`check` no admite `--dry-run` (ya es de solo lectura): pasarlo termina con código 2. Acepta `--home DIR` para leer las elecciones de un workspace concreto (por defecto se localiza).

**Qué comprueba** (ids de la salida):

| Id | `OK` | `WARN` / `FAIL` / `INFO` |
|---|---|---|
| `python3` | `python3` disponible | `FAIL` si falta |
| `git` | `git` disponible | `FAIL` si falta |
| `instalada` | (solo aparece si no hay copia) | `WARN`: no existe `~/.copilot/arkana-statusline` → `/arkana-statusline:install` |
| `copia` | todos los ficheros instalados coinciden (SHA-256) con los del plugin | `WARN`: **copia desactualizada** (cuántos ficheros y los tres primeros) → `/arkana-statusline:fix` |
| `statusline` | la `statusLine` de usuario es el despachador (`arkana-statusline/statusline.sh`) | `WARN`: no hay `statusLine` → `install`; `WARN`: la de usuario es **de otro** (otra herramienta la volvió a escribir) → `fix` o `install`; `INFO`: no existe `~/.copilot/settings.json`; `WARN`: ese fichero no es JSON plano (no se toca: se muestra el fragmento a añadir a mano) |
| `proveedores` | (siempre `INFO`) | lista los proveedores con su prioridad, o `ninguno` |
| `elecciones` | (`INFO`, solo con workspace) | lo elegido para cada componente: `arkana`, `other` o `sin elegir` |
| `otros-plugins` | ningún otro plugin habilitado cuyo nombre contenga «statusline» | `INFO`: lista los **plugins de statusline habilitados** (`enabledPlugins`); deben registrarse como proveedor y no pisar la de usuario |
| `plugin` | el plugin no figura como deshabilitado en `enabledPlugins` | `WARN`: está **explícitamente deshabilitado** → `copilot plugin enable arkana-statusline@arkana` |
| `humo` | la statusline instalada imprime al menos una línea con código 0 | `WARN`: `no está instalada`, no se pudo ejecutar, o falló |

**Códigos de salida.** 0 si no hay `FAIL` (los `WARN` no cambian el código); 1 si falta `python3` o `git`.

**Qué hacer con el resultado** (regla del skill): una sola línea si todo está `OK`; con `WARN`, proponer `/arkana-statusline:fix` (copia desactualizada) o `/arkana-statusline:install` (no instalada) y, si hay otra `statusLine`, `/arkana-statusline:fix` o `install` (la ajena queda como proveedor).

```
$ /arkana-statusline:check
OK|python3|disponible
OK|git|disponible
OK|copia|copia al día
OK|statusline|la statusLine de usuario es el despachador de arkana-statusline
OK|otros-plugins|ningún otro plugin de statusline
OK|plugin|plugin habilitado (o sin registro explícito)
OK|humo|1 líneas, rc 0/0
RESUMEN|0 FAIL|0 WARN
```

### `/arkana-statusline:fix`

**Para qué.** Reinstala la copia si está desactualizada y activa `statusLine` si no hay ninguna. Si Arkana ya había ocupado el hueco y otra herramienta lo pisó, lo recupera (la ajena pasa a ser un proveedor); **sin una instalación previa de Arkana no sustituye la `statusLine` de otro**: eso es `install`.

**Cuándo.** Cuando `check` avisa de `copia` desactualizada o de que no hay `statusLine`, o cuando la barra muestra `⚠ workspace no cargado` por una copia vieja del núcleo.

**Orden exacta.**

```bash
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" fix [--dry-run] [--json]
```

| Parámetro | Valores / por defecto | Efecto |
|---|---|---|
| `--dry-run` | opcional; por defecto no | No escribe nada; cada cambio sale como `DRY`. |
| `--json` | opcional; por defecto texto | Salida en JSON. |

`fix` **no** admite `--replace` (exit 2). En la práctica ejecuta la misma lógica que `install`, salvo que no toma el hueco si Arkana nunca lo ocupó: mismas escrituras (`~/.copilot/arkana-statusline/`, la `statusLine` de `~/.copilot/settings.json` con copia en `bak/`) y el mismo aborto con el fragmento si los ajustes no son JSON plano, misma prueba de humo, misma salida (la etiqueta del informe es `fix`). Si hay una `statusLine` ajena y Arkana ya había ocupado el hueco, la recupera y la deja como proveedor; si no, la deja como está y avisa con `WARN`.

**Pasos del skill.** 1) `check`; 2) si hay `WARN` de `copia` o de `statusline` (sin ninguna activa), `fix --dry-run` y, con confirmación del usuario, `fix`; 3) si hay una `statusLine` ajena sin instalación previa de Arkana, informar y proponer `install`.

```
$ /arkana-statusline:fix --dry-run
DRY|copia|4 ficheros se copiarían a ~/.copilot/arkana-statusline
OK|statusline|la statusLine de usuario ya es el despachador de arkana-statusline
RESUMEN|0 FAIL|0 WARN
```

### `/arkana-statusline:choose`

**Para qué.** Elegir qué statusline se ve al abrir Copilot CLI en un **componente** gobernado por ARKANA: la de Arkana, la que ya tenga configurada (proveedores) o volver a preguntar. En la carpeta de ARKANA no se elige: siempre se ve la de Arkana.

**Cuándo.** Cuando los hooks piden la pregunta (primera vez en un componente sin elección) o cuando la persona usuaria quiere cambiarla.

```bash
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" choose --component <alias> --use arkana|other|ask [--home DIR] [--dry-run] [--json]
```

| Parámetro | Valores / por defecto | Efecto |
|---|---|---|
| `--component` | alias del manifiesto; obligatorio | El componente. `arkana` se rechaza (exit 2), igual que uno desconocido. |
| `--use` | `arkana`, `other` o `ask`; obligatorio | `arkana`: se ve la de Arkana. `other`: la de los proveedores. `ask`: borra la elección y se vuelve a preguntar. |
| `--home` | opcional; por defecto se localiza | Carpeta de ARKANA; sin workspace termina con código 3. |
| `--dry-run` / `--json` | opcional | Sin escribir / salida en JSON. |

Guarda en `~/.arkana/statusline-copilot.json` (modo 0600), con la clave `<carpeta de ARKANA>|<alias>`. Se aplica en el siguiente render.

### `/arkana-statusline:uninstall`

**Para qué.** Retirar el despachador **antes de desinstalar el plugin**: devuelve la `statusLine` de usuario al proveedor de mayor prioridad (o la quita si no hay ninguno) y borra los ficheros de `~/.copilot/arkana-statusline/`. Solo toca la clave `statusLine` de `settings.json` (con copia previa). Conserva las copias `bak/` y las elecciones de `~/.arkana/statusline-copilot.json`. Repetible: si la `statusLine` de usuario no es del despachador, no la toca.

```bash
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" uninstall [--dry-run] [--json]
```

### `/arkana-statusline:provider`

**Para qué.** Gestionar los **proveedores** (las otras statuslines) y la recuperación automática del hueco de `statusLine`.

```bash
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" provider list [--json]
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" provider add --id <id> --command "<comando>" [--priority N] [--dry-run] [--json]
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" provider remove --id <id> [--dry-run] [--json]
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/ops.py" provider auto on|off [--dry-run] [--json]
```

| Acción | Efecto |
|---|---|
| `list` | Una línea por proveedor (`id`, prioridad y comando) y el estado de la recuperación automática. |
| `add` | Registra (o reemplaza si el `id` o el comando ya existen) un proveedor. Prioridad por defecto: 30 (gana la menor). Sirve para una statusline que no se capturó sola. |
| `remove` | Quita un proveedor por `id` (exit 1 si no existe). |
| `auto on\|off` | Activa (por defecto) o desactiva que Arkana recupere el hueco cuando otra herramienta lo pisa. |

### `/arkana-statusline:refresh`

**Para qué.** Hace `git fetch` de ARKANA y de los componentes para que `⇣` (commits por bajar) esté al día. **Solo descarga referencias**: no toca ficheros ni ramas locales. El estado local (`◌ ✚ ● ⇡` y la rama) no lo necesita: se recalcula en cada refresco de la barra.

**Relación con `arkana-workspace`.** Es **equivalente a `/arkana-workspace:sync`**: mismo propósito, mismas opciones (`--component`, `--no-fetch`, `--json`) y misma contención de red. `refresh` existe en este plugin para que la statusline sea autosuficiente sin `arkana-workspace` instalado.

**Orden exacta.**

```bash
python3 "<RAÍZ_DEL_PLUGIN>/scripts/lib/refresh.py" [--component <alias>]... [--no-fetch] [--json]
```

| Parámetro | Valores / por defecto | Efecto |
|---|---|---|
| `--component <alias>` | repetible; por defecto, **todos** los del manifiesto, ARKANA incluida | Limita el `fetch` a esos componentes. Vale el alias (en cualquier caso), la carpeta o el módulo (`dir:`, `mod:`, `alias:` fuerzan el tipo). Un alias que no existe en el manifiesto es un error `FAIL\|workspace` (código 3). |
| `--no-fetch` | opcional; por defecto se hace `fetch` | No toca la red: solo muestra el estado local actual de cada componente. |
| `--json` | opcional; por defecto texto | Salida en JSON (cada ítem lleva su `component`). |
| `--home <dir>` | opcional; por defecto se localiza el repo de Arkana | Ruta del repo de Arkana. Existe en el script pero **no figura en el `SKILL.md`**; útil para pruebas. |

**Qué hace por componente** (hasta 4 en paralelo):

1. Si la carpeta no es un repo git: `WARN|<alias>|no es un repositorio git`.
2. Sin `--no-fetch`: comprueba el **DNS del host remoto** (`remote_host` del manifiesto, tope de 3 s, una vez por host). **Sin VPN no intenta nada**: `WARN|<alias>|sin red: …`.
3. Si el repo tiene algún remoto, ejecuta `git fetch --quiet --prune` con **tope de 20 s** en su propio grupo de procesos. El **cortacircuitos** de red (compartido entre procesos, 60 s) evita esperar a los demás `fetch` tras un fallo o timeout del mismo host. Si falla: `WARN|<alias>|fetch falló: …`. Un repo sin remoto no se consulta.
4. Calcula el estado y lo imprime: `OK|<alias>|<rama> <indicadores>` (por ejemplo `develop ✓`, `develop ●2 ⇣5`; `sin estado git` si no se pudo leer).

El `fetch` actualiza `FETCH_HEAD`, de modo que `⇣` pasa de `⇣?` a su número durante los 30 minutos siguientes.

**Códigos de salida.** 0 (los `WARN` no cuentan); 1 si hay algún `FAIL`; 2 uso incorrecto; **3** si el workspace no se puede cargar o un `--component` no existe (`FAIL|workspace`).

**Pasos del skill.** Ejecutar el script y presentar una línea por componente; si hay `WARN` por red, sugerir `/arkana-workspace:check` (VPN, credenciales). **No** hacer `pull`, `merge`, `rebase`, `push` ni commit: integrar lo descargado es decisión del usuario.

```
$ /arkana-statusline:refresh
OK|arkana|develop ✓
OK|app|develop ✓ ⇣2
OK|api|develop ●3
WARN|app-web|sin red: no resuelve el DNS de <host>
OK|app-ui|develop ◌1 ⇣5
RESUMEN|0 FAIL|1 WARN

$ /arkana-statusline:refresh --component api --component app --no-fetch
```

(Ejemplo ilustrativo; el detalle exacto del `WARN` de red lo da el núcleo.)

## Coste real de la sesión

La statusline es la **única escritora** del coste real de cada sesión de Copilot, porque Copilot solo se lo entrega a ella (`ai_used.total_nano_aiu` en su entrada JSON; créditos de IA = nano ÷ 10⁹, sin convertir nunca a dólares).

| Aspecto | Valor |
|---|---|
| Fichero | `<arkana>/.arkana/arkana-statusline/state/sessions/<sid>.json` |
| Contenido | `{"session_id": "…", "cost_credits": 1.23, "ts": 1730000000}` (`ts` en segundos Unix) |
| Permisos | fichero **modo 600**, carpeta 700; escritura atómica (fichero temporal + `rename`) |
| Cuándo se escribe | solo **si cambia** el coste respecto a lo ya guardado, solo con coste > 0 (sin dato, nada), solo con un `session_id` válido (`[A-Za-z0-9_-]+`) y solo dentro de un workspace |
| Quién lo lee | los hooks de `arkana-agentic`, para su libro de sesiones (`/arkana-agentic:costs`); **pendiente (Ola 5)**: ese plugin aún lee el campo antiguo `cost_usd` |

**Limitación conocida.** Copilot solo ejecuta el comando de `statusLine` en el modo interactivo: con `copilot -p` (workers, scripts) **no se ejecuta** y por tanto no se escribe el coste de la sesión. En interactivo se comprobó (captura en tmux) que la barra se pinta, se refresca cada ~5 s y guarda `cost_credits`; el aspecto en el terminal de cada usuario no se ha verificado. Un método de coste que no dependa de la statusline queda como mejora pendiente.

## Variables de entorno

Las únicas que lee el código del plugin y el núcleo que usa:

| Variable | Dónde | Efecto |
|---|---|---|
| `COLUMNS` | statusline | Ancho del terminal para el ajuste (si no, se mide el terminal; por defecto 120) |
| `COPILOT_HOME` | `ops.py`, `u001` | Carpeta de usuario de Copilot en lugar de `~/.copilot` (el comando de `statusLine` lleva entonces la ruta absoluta) |
| `ARKANA_HOME` | núcleo (`locate`) | Carpeta del repo de Arkana; tiene prioridad sobre buscarla subiendo desde el directorio de trabajo |
| `ARKANA_STATUSLINE_DIR` | statusline | Sustituye a `<arkana>/.arkana/arkana-statusline` como base del coste de sesión (las pruebas la usan) |
| `ARKANA_AGENTIC_DIR` | statusline | Sustituye a `<arkana>/.arkana/arkana-agentic` como base donde buscar `run/linea.json` |
| `ARKANA_NET_BREAKER_FILE` | núcleo (`netguard`) | Fichero del cortacircuitos de red de `refresh` (por defecto, uno en el directorio temporal por usuario) |

`statusline.sh` arranca Python con `-I` (modo aislado): ignora `PYTHONPATH` y el directorio de usuario, pero las variables `ARKANA_*` y `COLUMNS` se leen igual. El plugin no usa más variables de entorno.

## Instalación

```bash
copilot plugin marketplace add <ruta>      # una vez, si no está ya
copilot plugin install arkana-statusline@arkana
```

Después, `/arkana-statusline:install` (con `--dry-run` primero), reiniciar con `/restart` (o abrir una sesión nueva), comprobar con `/env` y `/arkana-statusline:check`. Los hooks y skills de plugin **solo cargan en carpetas confiadas** (`/add-dir` o la confianza de carpeta de Copilot). Una statusline la ejecuta Copilot CLI como **comando de usuario, sin raíz de plugin**: por eso `install` **copia** los ficheros a `~/.copilot/arkana-statusline/` (`statusline.sh`, `dispatch.py`, `statusline.py` y `arkana_core/`, que viajan juntos) y apunta `statusLine` a esa copia. Cuando se actualiza el plugin, hay que volver a ejecutar `install` (o `fix`) para refrescar la copia; `check` avisa si está desactualizada.

Dentro de `~/.copilot/arkana-statusline/`: `statusline.sh`, `dispatch.py`, `statusline.py`, `arkana_core/` y `bak/` (copias de `settings.json`). Las elecciones y los proveedores están en `~/.arkana/statusline-copilot.json`.

## Pruebas y desarrollo

```bash
bash tests/run-tests.sh [-v|-q] [-k <patrón>]      # sin red, sin API y sin tocar ~/.copilot (repos git locales)
```

| Fichero | Cubre |
|---|---|
| `tests/test_render.py` | render y ajuste de ancho |
| `tests/test_cost.py` | escritura del coste de sesión |
| `tests/test_ops.py` | `install`, `check`, `fix`, `choose`, `uninstall`, `provider`, la recuperación del hueco y los hooks |
| `tests/test_dispatch.py` | el despachador: qué se ve según la carpeta, la elección y los proveedores |
| `tests/test_refresh.py` | `refresh` |
| `tests/lab.py` | utilidades de las pruebas |

- **Render como función pura.** `render(data, width)` y `fit_line1(items, usable)` no leen nada: reciben los datos ya recogidos (`collect`) y devuelven las líneas. Las **pruebas doradas** fijan la salida a **200, 120, 80 y 50 columnas**.
- **Entrada/salida.** `statusline.sh` hace `exec python3 -I dispatch.py` (el `.py` hermano, resolviendo enlaces simbólicos); el despachador ejecuta `statusline.py` o un proveedor con la misma entrada; el render es Python estándar (solo biblioteca estándar) para poder probar el ancho como función pura. Lee el JSON de Copilot por stdin y escribe las líneas por stdout. Se puede probar a mano:

  ```bash
  echo '{"workspace":{"current_dir":"."},"model":{"display_name":"claude-sonnet-5.5 · medium"},"session_id":"demo","context_window":{"used_percentage":61},"ai_used":{"total_nano_aiu":1230000000}}' | COLUMNS=120 bash statusline/statusline.sh
  ```
- **Núcleo vendorizado.** La fuente de `arkana_core` está en `lib/arkana_core/`; este plugin lleva su copia en `scripts/_core/` (un plugin instalado no puede leer a otro). Se regenera con `bash ../../scripts/vendor-core.sh` (y `--check` verifica que está al día). `install` copia esa copia a `~/.copilot/arkana-statusline/arkana_core/`.
- `arkana-plugin.json` declara los skills (`install`, `check`, `fix`, `refresh`, `choose`, `uninstall`, `provider`), los hooks `sessionStart` y `userPromptSubmitted`, el comando de `check` y los datos locales `arkana-statusline/state/sessions/` y `state/asked/`.
