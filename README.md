# job-helper

Ayuda para mi búsqueda de trabajo: una lista diaria con las 5 ofertas de LinkedIn que mejor encajan con mi perfil.

**Estado:** el dominio modela la oferta de LinkedIn, los criterios, el filtro de exclusión, la deduplicación por ID de LinkedIn, el presupuesto de volumen con sus topes duros, el ritmo humano, las señales de riesgo de una página, las URLs de búsqueda y la extracción de tarjetas y del detalle de oferta a partir del HTML. La aplicación tiene el freno (`RunBrake`), los puertos de bloqueo, de log, de sesión y de página de navegador, y el puerto `OfferSource`. La infraestructura lee `criteria.yaml`, abre y cierra la sesión de Chrome (`ChromeSession`), espera de verdad (`pause`), guarda el bloqueo y el log en `data/` y recoge ofertas de LinkedIn (`LinkedInOfferSource`). Nada cablea todavía la recolección, el ritmo humano ni el freno a un flujo diario: salvo el modo «primer login», ningún comando los ejecuta. El modelo de puntuación y la presentación no existen, así que el proyecto todavía no puntúa ofertas ni entrega la lista diaria.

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

Las URLs del log no llevan consulta ni fragmento. Solo se conservan completas las rutas `/jobs/search/` y `/jobs/view/<id>` con un id numérico, sin distinguir mayúsculas; cualquier otra ruta se reduce a su primer segmento (`/in/`, `/company/`, `/login/`; un id no numérico de `/jobs/view/` queda en `/jobs/`), así que no queda el alias ni el identificador de ninguna persona o empresa. `run-block` y `runs.jsonl` se conservan hasta que los borras tú; no hay borrado automático. `data/` y `.job-helper/` están fuera de git.

## Recolección de ofertas

`LinkedInOfferSource` (`src/job_helper/infrastructure/browser/linkedin_offer_source.py`) cumple el puerto `OfferSource`: recibe los `Criteria` y los IDs ya vistos y devuelve las ofertas que superan el segundo filtro, en orden, con el presupuesto final. Es de solo lectura: navega con `goto`, hace scroll y lee el HTML; no escribe en la página, no hace clic, no inicia sesión y no visita perfiles.

- **URLs de búsqueda:** `build_search_urls` construye una URL de `https://www.linkedin.com/jobs/search/` por cada búsqueda de `criteria.yaml`, en orden y sin repetidas. `keywords` sale de `roles` y `location` de `locations`, unidos con ` OR `; `f_TPR` sale de `posted_within` (sin el prefijo `f_TPR=`) y `f_WT` de `modalities` (`onsite` es 1, `remote` es 2, `hybrid` es 3 y `unknown` no aporta código). Un parámetro sin valor se omite. Los idiomas aceptados no generan parámetro: se filtran después con `exclude_offer`. La URL solo se pasa a `goto`.
- **Por búsqueda:** abre la URL, consulta el freno con la URL y el título reales, espera, hace scroll por pasos con pausas de `HumanPacer` (5 pasos de 800 píxeles por defecto, configurables en el constructor) y extrae las tarjetas del HTML: ID, título, empresa y ubicación, sin depender de clases CSS.
- **Por oferta:** salta las tarjetas con un ID ya visto (los de entrada o los procesados antes en la ejecución) y las que `exclude_offer` descarta con los datos de la tarjeta; ninguna consume apertura. Abre el resto, consulta el freno, extrae del detalle la descripción (sección «Descripción»), el contacto (`hiring_contact`, sección «Conoce al equipo de contratación»), las señales de confianza de la empresa y su tamaño, y espera un tiempo de lectura calculado con la descripción extraída (`reading_time`). Las secciones se reconocen por el texto de sus encabezados en español. Con la descripción aplica `exclude_offer` otra vez: la oferta excluida no se emite, pero su apertura ya está contada.
- **Topes duros:** `cap_limits` limita `limits` a 3 búsquedas, 30 ofertas abiertas y 3 perfiles visitados, aunque `criteria.yaml` pida más; un valor negativo vale 0, y uno menor que el tope no cambia. La recolección no abre más de lo que fija el presupuesto.
- **Freno:** cada página pasa por `RunBrake` antes del scroll y de la extracción. Con una señal se para todo y `RiskDetectedError` o `RunBlockedError` suben sin silenciarse. Un fallo técnico de la página sube tal cual, sin texto de la página.

### Aviso sobre datos de personas reclutadoras

La recolección lee de cada oferta el nombre y el cargo de las personas reclutadoras (`hiring_contact`), que son datos personales de terceros.

- **Responsable:** yo, la persona que usa y mantiene este proyecto.
- **Finalidad:** mostrarme el contacto de las ofertas que decido abrir, dentro de mi búsqueda de empleo.
- **Base:** interés legítimo en mi búsqueda de empleo (RGPD 6.1.f).
- **Conservación:** el dato solo vive en memoria durante la ejecución. No se escribe en disco, ni en el log, ni en mensajes de error, y no se envía a ningún servicio.
- **Derechos:** al no guardarse nada, no queda copia que acceder, rectificar o suprimir. Cualquier persona afectada puede dirigirse a mí como responsable del repositorio.

## Cómo se trabaja

El proyecto usa [delivery-workflow](https://github.com/venturars/delivery-workflow) en simple mode: los cambios van en `staging`, una tarea cada vez, y llegan a `main` con una pull request.

## Límites

- Las pausas aleatorias evitan un ritmo de intervalos fijos, pero no se oculta la automatización ante LinkedIn.
- El perfil, los criterios y los resultados se quedan en tu ordenador, fuera de git.

La organización del código está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
