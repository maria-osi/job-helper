# job-helper

Ayuda para mi búsqueda de trabajo: una lista diaria con las 5 ofertas de LinkedIn que mejor encajan con mi perfil.

**Estado:** el dominio modela la oferta de LinkedIn, los criterios, el filtro de exclusión, la deduplicación por ID de LinkedIn y el presupuesto de volumen. Aplicación, infraestructura y presentación siguen sin construir, así que el proyecto todavía no obtiene ni puntúa ofertas.

## Puesta en marcha

Necesitas [uv](https://docs.astral.sh/uv/). Para el flujo de trabajo, además APM, Node 24 o posterior y GitHub CLI.

```bash
git clone https://github.com/maria-osi/job-helper.git
cd job-helper
uv sync
apm install --frozen
cp .env.example .env
```

Rellena `GITHUB_TOKEN` en `.env`. `OLLAMA_BASE_URL` y `OLLAMA_MODEL` no hacen falta todavía: el proyecto no usa el modelo local. Después ejecuta `/configure-models` en Claude Code.

## Comprobaciones

```bash
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

## Perfil y criterios

El repositorio guarda solo plantillas con datos ficticios: `profile.example.md` (texto libre con tu perfil) y `criteria.example.yaml` (criterios de búsqueda, exclusiones y rúbrica). Cópialas a los ficheros reales y rellénalas en local:

```bash
cp profile.example.md profile.md
cp criteria.example.yaml criteria.yaml
```

`.gitignore` deja fuera `profile.md` y `criteria.yaml`, así que `git status` no los muestra. Edita siempre las copias, nunca las plantillas. Ningún código lee todavía estos ficheros. Ver también [Límites](#límites).

## Cómo se trabaja

El proyecto usa [delivery-workflow](https://github.com/venturars/delivery-workflow) en simple mode: los cambios van en `staging`, una tarea cada vez, y llegan a `main` con una pull request.

## Límites

- No se simula comportamiento humano ni se oculta la automatización ante LinkedIn.
- El perfil, los criterios y los resultados se quedan en tu ordenador, fuera de git.

La organización del código está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
