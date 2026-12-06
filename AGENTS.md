# job-helper

Ayuda personal para la búsqueda de empleo: una lista diaria con las 5 ofertas de LinkedIn que mejor encajan con mi perfil.
Python con uv, arquitectura en capas y un notebook como presentación.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): qué es el proyecto, cómo ponerlo en marcha, cómo se leen el perfil y los criterios, la lista diaria con su memoria semántica, el chat de ofertas con Groq, el borrado manual y sus límites.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): para qué sirve el proyecto, qué entra y qué no, qué reglas no se negocian y cómo se tratan los datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): dónde va cada pieza de código, qué capa puede importar a cuál y cómo se nombran las cosas.

## Comandos

- Instalar: `uv sync`
- Probar: `uv run pytest`
- Lint: `uv run ruff check`
- Formato: `uv run ruff format --check`
- Fronteras entre capas: `uv run lint-imports`
- Memoria semántica: Qdrant en `127.0.0.1:6334` con el volumen `data/mem0-qdrant`, Ollama en marcha con `qwen3-embedding:0.6b` y las variables `AI_API_KEY` y `AI_CHAT_MODEL` de `.env` (README, «Lista diaria y memoria»).
- Chat de ofertas: Groq con `AI_API_KEY` y `AI_CHAT_MODEL` de `.env` (README, «Chat de ofertas»).
- Arranque: los notebooks `notebooks/daily_shortlist.ipynb` y `notebooks/offer_chat.ipynb` con `uv run --env-file .env jupyter lab`.

## Cómo se trabaja

Simple mode con [delivery-workflow](https://github.com/venturars/delivery-workflow): una persona sola, los cambios van en `staging`, una tarea cada vez, y llegan a la rama base `main` con una pull request que se fusiona con merge commit. Cada tarea es una issue con su spec, su plan y sus tasks.

## Lo que no se commitea ni se edita a mano

- Lo que lista `.gitignore`: los secretos de `.env`, los datos personales (`profile.md`, `criteria.yaml`, `data/`, `output/`), la memoria local del agente y las cachés.
- Lo que genera APM: `apm_modules/`, `apm.lock.yaml`, `.claude/` y `.mcp.json`. Se actualizan con `apm install` o `apm update`, nunca a mano.
- Las plantillas `profile.example.md` y `criteria.example.yaml` llevan solo datos ficticios. Los datos reales van en las copias locales.

## Idioma

Documentación, specs y respuestas en español. Commits en inglés, con conventional commits. Títulos de issues e identificadores de código en inglés.
