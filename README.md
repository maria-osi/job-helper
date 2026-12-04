# job-helper

Ayuda para mi búsqueda de trabajo: una lista diaria con las 5 ofertas de LinkedIn que mejor encajan con mi perfil.

**Estado:** el dominio modela la oferta de LinkedIn, los criterios, el filtro de exclusión, la deduplicación por ID de LinkedIn, el presupuesto de volumen, el ritmo humano y las señales de riesgo de una página. La aplicación tiene el freno (`RunBrake`) y los puertos de bloqueo, de log y de sesión de navegador. La infraestructura lee `criteria.yaml`, abre y cierra la sesión de Chrome (`ChromeSession`), espera de verdad (`pause`) y guarda el bloqueo y el log en `data/`. El ritmo humano, el freno y la sesión de Chrome todavía no están cableados a ningún flujo: salvo el modo «primer login», nada los ejecuta. La navegación, las fuentes de ofertas, el modelo de puntuación y la presentación no existen, así que el proyecto todavía no obtiene ni puntúa ofertas.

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

## Sesión de Chrome y freno

La sesión usa Chrome instalado en tu ordenador con un perfil dedicado en `.job-helper/chrome-profile`, fuera de git. `ChromeSession` lo lanza con el puerto de depuración solo en `127.0.0.1`, conecta por CDP y comprueba que `navigator.webdriver` no está activo y que existe la cookie `li_at`. Si falta Chrome, el proceso muere o no hay sesión iniciada, lanza `ChromeSessionError` sin rutas ni valores en el mensaje.

### Primer login

Antes de la primera ejecución, inicia sesión en LinkedIn a mano en el perfil dedicado:

```bash
uv run job-helper-first-login
```

Se abre Chrome visible con ese perfil, sin puerto de depuración y sin automatización. Inicia sesión y cierra Chrome: el comando termina cuando se cierra. La sesión queda en el perfil para las ejecuciones siguientes.

### Freno y bloqueo

`RunBrake` mira cada página que visita la ejecución. Si detecta un CAPTCHA, actividad inusual o el cierre de sesión, escribe `data/run-block`, añade el registro de la ejecución y lanza `RiskDetectedError`. Mientras `data/run-block` exista, una ejecución nueva falla con `RunBlockedError`.

Para reanudar tras un bloqueo, revisa en LinkedIn qué ocurrió y borra el fichero a mano:

```bash
rm data/run-block
```

Ningún código lo borra.

### Qué guarda `data/`

| Fichero | Contenido |
| --- | --- |
| `chrome-port` | Puerto de depuración de la sesión en curso. Se borra al cerrarla |
| `run-block` | Señal que frenó la ejecución y su fecha |
| `runs.jsonl` | Una línea por ejecución: inicio y fin, páginas visitadas, límites, señal y resultado |

Las URLs del log no llevan consulta ni fragmento, y las rutas bajo `/in/` se reducen a `/in/`, así que no queda el alias de ningún perfil. `run-block` y `runs.jsonl` se conservan hasta que los borras tú; no hay borrado automático. `data/` y `.job-helper/` están fuera de git.

## Cómo se trabaja

El proyecto usa [delivery-workflow](https://github.com/venturars/delivery-workflow) en simple mode: los cambios van en `staging`, una tarea cada vez, y llegan a `main` con una pull request.

## Límites

- Las pausas aleatorias evitan un ritmo de intervalos fijos, pero no se oculta la automatización ante LinkedIn.
- El perfil, los criterios y los resultados se quedan en tu ordenador, fuera de git.

La organización del código está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
