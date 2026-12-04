# job-helper

Ayuda para mi búsqueda de trabajo: una lista diaria con las 5 ofertas de LinkedIn que mejor encajan con mi perfil.

**Estado:** el proyecto puntúa las ofertas de LinkedIn y arma la lista diaria de hasta cinco. El dominio modela la oferta, los criterios, la exclusión, la puntuación determinista, el estado de cada oferta y los plazos de conservación. La aplicación tiene el caso de uso `build_daily_shortlist`, el de borrado manual `build_purge_old_offers`, el freno (`RunBrake`) y los puertos. La infraestructura lee `criteria.yaml` y `profile.md`, abre la sesión de Chrome, recoge ofertas (`LinkedInOfferSource`), guarda el estado en SQLite y la memoria semántica en Mem0 con Qdrant. El paquete `job_helper.bootstrap` monta los casos de uso. El notebook `notebooks/daily_shortlist.ipynb` ejecuta la lista diaria.

## Puesta en marcha

Necesitas [uv](https://docs.astral.sh/uv/). Para el flujo de trabajo, además APM, Node 24 o posterior y GitHub CLI.

```bash
git clone https://github.com/maria-osi/job-helper.git
cd job-helper
uv sync
apm install --frozen
cp .env.example .env
```

Rellena `GITHUB_TOKEN` en `.env`. `OLLAMA_BASE_URL` y `OLLAMA_MODEL` no hacen falta: el proyecto no usa el modelo local. Las variables `AI_*` solo hacen falta para la lista diaria y el borrado de ofertas (ver [Lista diaria y memoria](#lista-diaria-y-memoria)). Después ejecuta `/configure-models` en Claude Code.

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

`find_criteria` (`src/job_helper/infrastructure/storage/criteria_file.py`) lee el fichero en UTF-8 y devuelve un `Criteria` del dominio. Si no recibe ruta, lee `criteria.yaml` en el directorio de trabajo. Todas las claves son obligatorias, no hay valores por defecto y una clave desconocida se rechaza. Un fichero ausente, ilegible o de contenido no válido lanza `CriteriaFileError`, con la ruta y el campo en el mensaje (por ejemplo `searches[0].modality`) y sin valores del fichero. Las reglas del dominio, como que los pesos de la rúbrica sumen 100, fallan con su propio `DomainError`. `FileProfileSource` lee `profile.md` en UTF-8 como texto.

Claves que fijan el contrato de la plantilla:

- `accepted_languages` (primer nivel, obligatorio): idiomas que la oferta puede exigir sin descartarse. Es la fuente del filtro de idioma.
- `modality` en cada búsqueda: un valor (`remote`, `hybrid`, `onsite` o `unknown`) o una lista no vacía de ellos. En `preferences`, `modality` sigue siendo un único valor.
- `exclusions.required_languages`: ya no define los idiomas aceptados. La plantilla lo deja vacío.

- `preferences.desired_seniority` (obligatorio): `junior`, `mid` o `senior`. La plantilla trae `mid`.

Si ya tienes un `criteria.yaml`, añade `accepted_languages` y `preferences.desired_seniority` y vacía `exclusions.required_languages`; sin alguno de los dos, `find_criteria` falla con `content_invalid` y el nombre del campo.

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
| `runs.jsonl` | Una línea por ejecución (también las de la lista diaria): inicio y fin, páginas visitadas, límites, señal y resultado |
| `offer-state.sqlite` | Estado de cada oferta (`visto`, `rechazado`, `aplicado`) con su fecha |
| `mem0-qdrant/` | Datos del Qdrant de la memoria semántica (vectores y descripciones) |
| `mem0_history.db`, `mem0/` | Historial y configuración de Mem0 |

Las URLs del log no llevan consulta ni fragmento. Solo se conservan completas las rutas `/jobs/search/` y `/jobs/view/<id>` con un id numérico, sin distinguir mayúsculas; cualquier otra ruta se reduce a su primer segmento (`/in/`, `/company/`, `/login/`; un id no numérico de `/jobs/view/` queda en `/jobs/`), así que no queda el alias ni el identificador de ninguna persona o empresa. `run-block`, `runs.jsonl` y `offer-state.sqlite` se conservan hasta que los borras tú; no hay borrado automático. Las descripciones y los vectores siguen los plazos de [Plazos y borrado manual](#plazos-y-borrado-manual). `data/` y `.job-helper/` están fuera de git.

## Recolección de ofertas

`LinkedInOfferSource` (`src/job_helper/infrastructure/browser/linkedin_offer_source.py`) cumple el puerto `OfferSource`: recibe los `Criteria` y los IDs ya vistos y devuelve las ofertas que superan el segundo filtro, en orden, con el presupuesto final. Es de solo lectura: navega con `goto`, hace scroll y lee el HTML; no escribe en la página, no hace clic, no inicia sesión y no visita perfiles.

- **URLs de búsqueda:** `build_search_urls` construye una URL de `https://www.linkedin.com/jobs/search/` por cada búsqueda de `criteria.yaml`, en orden y sin repetidas. `keywords` sale de `roles` y `location` de `locations`, unidos con ` OR `; `f_TPR` sale de `posted_within` (sin el prefijo `f_TPR=`) y `f_WT` de `modalities` (`onsite` es 1, `remote` es 2, `hybrid` es 3 y `unknown` no aporta código). Un parámetro sin valor se omite. Los idiomas aceptados no generan parámetro: se filtran después con `exclude_offer`. La URL solo se pasa a `goto`.
- **Por búsqueda:** abre la URL, consulta el freno con la URL y el título reales, espera, hace scroll por pasos con pausas de `HumanPacer` (5 pasos de 800 píxeles por defecto, configurables en el constructor) y extrae las tarjetas del HTML: ID, título, empresa y ubicación, sin depender de clases CSS.
- **Por oferta:** salta las tarjetas con un ID ya visto (los de entrada o los procesados antes en la ejecución) y las que `exclude_offer` descarta con los datos de la tarjeta; ninguna consume apertura. Abre el resto, consulta el freno, extrae del detalle la descripción (sección «Descripción»), el contacto (`hiring_contact`, sección «Conoce al equipo de contratación»), las señales de confianza de la empresa y su tamaño, y espera un tiempo de lectura calculado con la descripción extraída (`reading_time`). Las secciones se reconocen por el texto de sus encabezados en español. Con la descripción aplica `exclude_offer` otra vez: la oferta excluida no se emite, pero su apertura ya está contada.
- **Topes duros:** `cap_limits` limita `limits` a 3 búsquedas, 30 ofertas abiertas y 3 perfiles visitados, aunque `criteria.yaml` pida más; un valor negativo vale 0, y uno menor que el tope no cambia. La recolección no abre más de lo que fija el presupuesto.
- **Freno:** cada página pasa por `RunBrake` antes del scroll y de la extracción. Con una señal se para todo y `RiskDetectedError` o `RunBlockedError` suben sin silenciarse. Un fallo técnico de la página sube tal cual, sin texto de la página.

### Aviso a las personas reclutadoras

La recolección lee de cada oferta el nombre y el cargo de las personas reclutadoras (`hiring_contact`), que son datos personales de terceros.

- **Responsable:** yo, la persona que usa y mantiene este proyecto.
- **Finalidad:** mostrarme el contacto de las ofertas que decido abrir, dentro de mi búsqueda de empleo.
- **Base:** interés legítimo en mi búsqueda de empleo (RGPD 6.1.f).
- **Conservación de `hiring_contact`:** solo vive en memoria durante la ejecución. No se escribe en disco, ni en el log, ni en mensajes de error, y no se envía a ningún servicio.
- **Descripción de la oferta:** puede nombrar a personas reclutadoras. Se envía a la API de IA configurada para calcular su embedding y se guarda en Qdrant y en el historial de Mem0: 30 días de uso, 5 años bloqueada y después se suprime con el borrado manual (ver [Plazos y borrado manual](#plazos-y-borrado-manual)).
- **Derechos:** de `hiring_contact` no queda copia. Si una descripción guardada te nombra, puedes dirigirte a mí como responsable del repositorio para acceder a ella, rectificarla o que la suprima.

## Lista diaria y memoria

`build_daily_shortlist_service` (en `job_helper.bootstrap`) monta el caso de uso `build_daily_shortlist`. Lee `profile.md` y `criteria.yaml`, recoge ofertas, descarta las que ya conoce por su estado (`visto`, `rechazado` o `aplicado`), las puntúa de 0 a 100 con reglas fijas, sin modelo ni azar, y devuelve como máximo cinco con su total, sus seis subpuntuaciones y sus señales de confianza. Una lista vacía no es un error. Recibe la página de Chrome ya abierta, las rutas, `data_dir` y los ajustes de IA: no lee `.env` ni el entorno, y quien lo llama abre y cierra Chrome.

La memoria semántica guarda en Mem0 el perfil (reemplaza la copia anterior) y, de cada oferta puntuada (haya o no entrado en la lista), su ID, título, empresa, URL, descripción, total y la fecha `saved_at`. Después marca `visto` cada una. Mem0 se llama sin inferencia: no extrae hechos y la lista no lee la memoria de ofertas.

### Qué sale de tu ordenador

La API de IA configurada solo calcula embeddings (`text-embedding-3-small`) y recibe el texto del perfil y el título y la descripción de cada oferta guardada. No recibe `hiring_contact`, la clave de LinkedIn ni el contenido de `data/`. El proveedor y sus subencargados reciben esos textos. Antes de usar datos reales, confirma el contrato de encargo de tratamiento con el proveedor de la API, sus subencargados y las transferencias internacionales.

### Variables y Qdrant

| Variable | Uso |
| --- | --- |
| `AI_BASE_URL` | URL `http` o `https` de una API compatible con OpenAI que sirva `text-embedding-3-small` (por ejemplo, la de OpenAI o la de OpenCode) |
| `AI_API_KEY` | Clave de la API. Es un secreto: va solo en `.env` |
| `AI_CHAT_MODEL` | Modelo de chat que Mem0 exige en su configuración (vacío usa `gpt-4o-mini`). Con Mem0 sin inferencia no se llama |

Los vectores van a un Qdrant propio en `127.0.0.1:6334`, separado del Qdrant del RAG de documentación. Arráncalo con los datos en `data/mem0-qdrant`:

```bash
docker run -d -p 127.0.0.1:6334:6333 -v "$PWD/data/mem0-qdrant:/qdrant/storage" qdrant/qdrant
```

El volumen es obligatorio: sin él los vectores quedan fuera de `data/` y de la carpeta que este proyecto ignora en git. Mem0 guarda su historial en `data/mem0_history.db` y su configuración en `data/mem0/`, y la telemetría de Mem0 queda desactivada. La configuración se valida antes de abrir LinkedIn o guardar nada; un error nombra la variable, nunca su valor.

### Plazos y borrado manual

- A los 30 días de `saved_at`, una oferta queda bloqueada: se conserva solo por obligación de conservación y el flujo normal no la usa.
- Pasados 5 años de bloqueo, se suprime: se borran su vector de Qdrant y su historial en Mem0. El perfil y las ofertas recientes o bloqueadas se conservan.

Los dos plazos son constantes de la aplicación. El plazo de 5 años es una decisión del proyecto, tomada como criterio general de prescripción de acciones personales (LOPDGDD 32.1); no es un plazo legal verificado. Nada borra de forma automática: lo ejecutas tú.

```python
import os
from pathlib import Path

from job_helper.bootstrap import build_purge_old_offers_service
from job_helper.infrastructure.ai.settings import load_ai_settings

purge = build_purge_old_offers_service(
    data_dir=Path("data"), ai=load_ai_settings(os.environ)
)
print(f"Ofertas suprimidas: {purge()}")
```

Ejecútalo con las variables cargadas, por ejemplo con `uv run --env-file .env python purge.py`. Devuelve cuántas ofertas suprimió. Una oferta sin `saved_at` legible no se borra. Si se interrumpe, repetirlo es seguro.

### Notebook

`list_daily_shortlist(environ=, profile_path=, criteria_path=, data_dir=)` (en `job_helper.bootstrap`) valida la configuración de la API, abre Chrome, ejecuta la lista y cierra la sesión siempre. Todo fallo sale como `DailyShortlistError` con un mensaje seguro; los errores desconocidos llevan un texto genérico, sin causa ni valores.

Para usar `notebooks/daily_shortlist.ipynb`: carga el `.env` antes de arrancar Jupyter (`uv run --env-file .env jupyter lab`), con Qdrant levantado y la sesión de LinkedIn iniciada, y ejecuta las celdas en orden. Muestra hasta cinco ofertas con sus seis subpuntuaciones, el total y las señales de confianza. No se ejecuta solo y se guarda sin salidas. Si la sesión está cerrada, muestra el mensaje y puede dejar `data/run-block`: bórralo a mano.

## Cómo se trabaja

El proyecto usa [delivery-workflow](https://github.com/venturars/delivery-workflow) en simple mode: los cambios van en `staging`, una tarea cada vez, y llegan a `main` con una pull request.

## Límites

- Las pausas aleatorias evitan un ritmo de intervalos fijos, pero no se oculta la automatización ante LinkedIn.
- El perfil, los criterios y los resultados se quedan en tu ordenador, fuera de git. Solo el texto del perfil y el título y la descripción de las ofertas guardadas salen hacia la API de IA configurada.
- No hay comando ni interfaz para marcar ofertas como `rechazado` o `aplicado`, ni para borrar: se usan desde Python. La lista diaria se lanza desde el notebook.

La organización del código está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
