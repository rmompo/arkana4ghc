# Arkana plugins

Marketplace local de plugins de [GitHub Copilot CLI](https://docs.github.com/copilot/concepts/agents/about-copilot-cli) para gobernar, con Copilot, un **workspace multi-repo**: un repositorio de gobierno (ARKANA) y los repositorios del proyecto (los componentes). Port de `arkana4cc` (Claude Code); estado en [`PORT.md`](PORT.md).

Licencia: [MIT](LICENSE). Autor: R. Mompó Pavesi.

## Contenido del repositorio

```
.
├── .github/plugin/marketplace.json   el marketplace `arkana`
├── plugins/             los plugins (empieza por plugins/README.md)
│   ├── docs/            contratos comunes: plugin, salida, disposición de datos
│   └── arkana-{workspace,messaging,statusline,agentic,knowledge,todo,evolve}/
├── lib/arkana_core/     fuente canónica del núcleo común (con sus tests)
└── scripts/
    ├── vendor-core.sh   copia el núcleo en cada plugin (scripts/_core/) y lo vigila con --check
    └── run-all-tests.sh lanza todas las suites
```

El núcleo se copia dentro de cada plugin porque un plugin instalado no puede leer a otro. **No se edita `scripts/_core/`**: se cambia `lib/arkana_core/` y se regenera.

Versiones base de `arkana4cc` (fork definitivo, sin seguimiento del origen; D-15): arkana 1.1.14 · arkana-workspace 6.2.43 · arkana-messaging 2.1.25 · arkana-statusline 1.4.3 · arkana-agentic 0.10.30 · arkana-knowledge 2.0.32 · arkana-todo 1.1.36 · arkana-note 1.1.16 · arkana-evolve 0.6.4.

## Limitaciones respecto a Claude Code

Resumen en [`LIMITACIONES.md`](LIMITACIONES.md) (permisos por hook y no por motor, sin `systemMessage` ni `FileChanged`, créditos en vez de USD, statusline de un solo slot y solo interactiva, workers sin shell y sin tope duro de coste por intento). Estado y decisiones del port en [`PORT.md`](PORT.md).

## Puesta en marcha

```bash
copilot plugin marketplace add <ruta-a-este-repo>        # la raíz del repo, donde está .github/plugin/marketplace.json
copilot plugin install arkana@arkana                # instalador guiado: /arkana:install
copilot plugin install arkana-workspace@arkana      # y los que quieras: arkana-messaging, arkana-agentic, arkana-statusline, arkana-knowledge, arkana-todo, arkana-note, arkana-evolve
```

La secuencia de instalación en un workspace está en [`plugins/README.md`](plugins/README.md#puesta-en-marcha).

## Desarrollo

```bash
bash scripts/vendor-core.sh --check          # las copias del núcleo coinciden con lib/arkana_core
bash scripts/vendor-core.sh                  # regenerarlas tras tocar lib/arkana_core
bash scripts/run-all-tests.sh --quick        # todas las suites sin e2e (≈1 min); sin --quick incluye las e2e (≈3 min)
bash scripts/run-all-tests.sh --only workspace
python3 -B scripts/lint-port.py              # lint del port: skills, manifiestos y hooks de Copilot CLI
```

Las pruebas no usan red ni API real y no tocan `~/.copilot`. La batería de contención (`--containment`) usa `copilot` real y consume créditos (≈ 55 por pasada completa).

## Principios

- **Sin proyectos concretos en el código.** Componentes, rutas, tipos, formatos de commit, herramientas y registros se declaran en la configuración (el manifiesto y `config tools`).
- **Extensiones opcionales apagadas por defecto**: el formato de commit `ia4d` (la integración con Jira queda fuera de este port, D-02).
- **Herramientas del sistema: se usan las que hay y se piden las que faltan.** Arkana aprovecha lo que ya trae el entorno (contenedor o máquina). Si necesita otra herramienta o paquete, **se lo pide a la persona usuaria** indicando cuál, para qué y el comando exacto; **jamás lo instala por su cuenta** (ni `sudo`, ni gestores de paquetes del sistema). Una herramienta opcional que falte reduce la función, no la rompe.
- **Nada de Arkana en los repos de trabajo.** Arkana no crea ni modifica `CLAUDE.md` ni `CLAUDE.local.md` en los repos del proyecto ni deja bloques en ellos: las directrices de cada sesión (convención de commits, reglas comunes, mensajería, reglas del orquestador) las inyectan los hooks de los plugins. Las notas propias de una copia de trabajo van en `ARKANA.local.md` (local; se excluye con `.git/info/exclude`, nunca con el `.gitignore`).
- **El conocimiento se comparte por git.** `arkana-knowledge/` (notas) y `arkana-docs/` (originales en `src/`, su Markdown en `md/` y los documentos elaborados en `out/`, en duplas `.md` + render) viven en el repositorio de ARKANA de cada proyecto, no en estos plugins. Todo lleva un UUID que no cambia; las personas ven alias.
