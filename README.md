# job-helper

Ayuda personal para buscar empleo: crea una lista diaria de hasta cinco ofertas de LinkedIn, publica en Notion las ofertas nuevas de un Excel local, consulta el catálogo guardado y prepara un CV y una carta para una oferta. Se ejecuta con tres notebooks y comandos de terminal.

## Requisitos

- [Python 3.13](https://www.python.org/downloads/) y [uv](https://docs.astral.sh/uv/).
- Chrome para recoger ofertas de LinkedIn.
- [Ollama](https://ollama.com/) y [Docker](https://docs.docker.com/get-started/get-docker/) para ejecutar Qdrant local y la memoria semántica de la lista diaria.
- Una cuenta de Groq y sus credenciales para puntuar, consultar ofertas y preparar candidaturas.
- Una integración de Notion si se publicarán las ofertas del Excel.
- Para contribuir: Node 24 o posterior, APM y GitHub CLI.

> **Aviso**
> El proyecto automatiza una parte de LinkedIn y puede enviar a Groq o Notion los datos descritos en la [guía de uso](docs/USAGE.md#límites). Lee sus límites y los documentos de privacidad antes de usar datos reales.

## Arranque

### 1. Entorno de desarrollo

```bash
git clone https://github.com/maria-osi/job-helper.git
cd job-helper
uv sync
apm install --frozen
```

En Claude Code, ejecuta `/configure-models` después de instalar el paquete APM.

### 2. Variables de entorno

```bash
cp .env.example .env
```

Como mínimo, configura `AI_API_KEY` y `AI_CHAT_MODEL` para las funciones con Groq. `.env.example` explica las credenciales de GitHub, Notion, la ruta del Excel, el directorio de datos personales y el contacto local del CV. `.env` contiene secretos y no se commitea.

### 3. Datos locales

```bash
cp profile.example.md profile.md
cp criteria.example.yaml criteria.yaml
```

Edita las copias con tus datos reales. Si `PERSONAL_DATA_DIR` apunta a otra carpeta, coloca allí esos ficheros y, para generar candidaturas, `master_cv.md`, `cv_template.tex` y `cover_letter_template.tex`.

### 4. Servicios y primera sesión

Arranca Qdrant en `127.0.0.1:6334`, inicia Ollama e instala `qwen3-embedding:0.6b`:

```bash
docker run -d -p 127.0.0.1:6334:6333 -v "$PWD/data/mem0-qdrant:/qdrant/storage" qdrant/qdrant
ollama pull qwen3-embedding:0.6b
```

Antes de recoger ofertas por primera vez, abre el perfil dedicado de Chrome e inicia sesión manualmente:

```bash
uv run job-helper-first-login
```

Después abre los notebooks con:

```bash
uv run --env-file .env jupyter lab
```

El uso de cada notebook, la publicación en Notion, la programación con `launchd`, la configuración completa y los límites están en [`docs/USAGE.md`](docs/USAGE.md).

## Cuando algo falla

| Señal | Qué hacer |
| --- | --- |
| LinkedIn pide una verificación | Resuélvela en Chrome, cierra Chrome, borra `data/run-block` y vuelve a ejecutar. |
| Falta configuración o un fichero local | Revisa `.env.example`, `profile.example.md`, `criteria.example.yaml` y la [guía de uso](docs/USAGE.md). |
| Falla la memoria semántica | Comprueba Qdrant en `127.0.0.1:6334`, Ollama y el modelo `qwen3-embedding:0.6b`. |
| Falla Groq o Notion | Comprueba las variables correspondientes y los requisitos de la operación en la [guía de uso](docs/USAGE.md). |

## Documentación

- [`docs/USAGE.md`](docs/USAGE.md): configuración, operaciones, datos, errores y límites.
- [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md): cómo proponer y verificar cambios.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): capas, dependencias y organización del código.
- [`docs/CONSTITUTION.md`](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [`docs/system-card.md`](docs/system-card.md): descripción del sistema y sus límites.
- [`docs/security.md`](docs/security.md): amenazas y controles de seguridad.
- [`docs/dpia.md`](docs/dpia.md): evaluación de impacto de protección de datos, aún pendiente.
- [`docs/ai-act.md`](docs/ai-act.md): análisis del AI Act.
- [`AGENTS.md`](AGENTS.md): contexto y reglas para agentes de IA.

## Desarrollo con agentes

El proyecto usa [delivery-workflow](https://github.com/venturars/delivery-workflow) mediante `apm.yml`, en simple mode. Se trabaja una tarea cada vez en `staging`; cada tarea tiene una issue con especificación, plan y tareas, y llega a `main` mediante una pull request con merge commit.

Antes de pedir revisión:

```bash
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Lee [`AGENTS.md`](AGENTS.md) y [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md) antes de modificar el proyecto.
