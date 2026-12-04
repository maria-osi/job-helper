# job-helper

Ayuda para mi búsqueda de trabajo: una lista diaria con las 5 ofertas de LinkedIn que mejor encajan con mi perfil.

**Estado:** el dominio modela la oferta de LinkedIn, los criterios, el filtro de exclusión, la deduplicación por ID de LinkedIn, el presupuesto de volumen y el ritmo humano. `HumanPacer` (`src/job_helper/domain/human_pacer.py`) calcula la espera inicial, el hueco entre pasos y el tiempo de lectura de un texto. Usa el `random.Random` que recibe y no espera. La infraestructura lee `criteria.yaml` y lo entrega como `Criteria`, y `pause(seconds)` (`src/job_helper/infrastructure/browser/pause.py`) hace la espera real. El ritmo humano todavía no está cableado a ningún flujo. Aplicación y presentación siguen sin construir, y las fuentes de ofertas y el modelo de puntuación tampoco existen, así que el proyecto todavía no obtiene ni puntúa ofertas.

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

`.gitignore` deja fuera `profile.md` y `criteria.yaml`, así que `git status` no los muestra. Edita siempre las copias, nunca las plantillas. Ver también [Límites](#límites).

### Cómo se lee `criteria.yaml`

`find_criteria` (`src/job_helper/infrastructure/storage/criteria_file.py`) lee el fichero en UTF-8 y devuelve un `Criteria` del dominio. Si no recibe ruta, lee `criteria.yaml` en el directorio de trabajo. Todas las claves son obligatorias, no hay valores por defecto y una clave desconocida se rechaza. Un fichero ausente, ilegible o de contenido no válido lanza `CriteriaFileError`, con la ruta y el campo en el mensaje (por ejemplo `searches[0].modality`) y sin valores del fichero. Las reglas del dominio, como que los pesos de la rúbrica sumen 100, fallan con su propio `DomainError`. Ningún código lee todavía `profile.md`.

Claves que fijan el contrato de la plantilla:

- `accepted_languages` (primer nivel, obligatorio): idiomas que la oferta puede exigir sin descartarse. Es la fuente del filtro de idioma.
- `modality` en cada búsqueda: un valor (`remote`, `hybrid`, `onsite` o `unknown`) o una lista no vacía de ellos. En `preferences`, `modality` sigue siendo un único valor.
- `exclusions.required_languages`: ya no define los idiomas aceptados. La plantilla lo deja vacío.

Si ya tienes un `criteria.yaml`, añade `accepted_languages` y vacía `exclusions.required_languages`; sin `accepted_languages`, `find_criteria` falla con `content_invalid` y el campo `accepted_languages`.

## Cómo se trabaja

El proyecto usa [delivery-workflow](https://github.com/venturars/delivery-workflow) en simple mode: los cambios van en `staging`, una tarea cada vez, y llegan a `main` con una pull request.

## Límites

- Las pausas aleatorias evitan un ritmo de intervalos fijos, pero no se oculta la automatización ante LinkedIn.
- El perfil, los criterios y los resultados se quedan en tu ordenador, fuera de git.

La organización del código está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
