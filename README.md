# job-helper

Ayuda para mi búsqueda de trabajo: una lista diaria con las 5 ofertas de LinkedIn que mejor encajan con mi perfil y, aparte, la publicación en Notion de las ofertas nuevas de un Excel local que superan mi umbral.

**Estado:** el proyecto puntúa las ofertas de LinkedIn y arma la lista diaria de hasta cinco. El dominio modela la oferta, los criterios, la exclusión, la puntuación determinista a partir del juicio de cobertura guardado, el estado de cada oferta, la búsqueda en el catálogo y los plazos de conservación. La aplicación tiene los casos de uso, el freno (`RunBrake`) y los puertos; el mapa de piezas está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). La infraestructura lee `criteria.yaml` y `profile.md`, abre la sesión de Chrome, recoge ofertas (`LinkedInOfferSource`), guarda el estado y el catálogo de ofertas en SQLite, la memoria semántica en Mem0 con Qdrant y embeddings de Ollama, y habla con Groq. La fuente `ExcelOfferSource` lee `Ofertas_AI.xlsx`, `build_publish_offers` puntúa esas ofertas y `NotionApiPublisher` publica las que superan el umbral en Notion; `job-helper-publish-offers` lo ejecuta y `job-helper-schedule-offers` genera el plist de `launchd` que lo programa (ver [Ofertas del Excel y Notion](#ofertas-del-excel-y-notion)). El paquete `job_helper.bootstrap` monta los casos de uso. Tres notebooks lo usan: `notebooks/daily_shortlist.ipynb` ejecuta la lista diaria, `notebooks/offer_chat.ipynb` responde preguntas sobre las ofertas guardadas y `notebooks/cv_cover_letter.ipynb` prepara el CV y la carta de una oferta del catálogo (ver [CV y carta de una oferta](#cv-y-carta-de-una-oferta)).

## Puesta en marcha

Necesitas [uv](https://docs.astral.sh/uv/). Para el flujo de trabajo, además APM, Node 24 o posterior y GitHub CLI.

```bash
git clone https://github.com/maria-osi/job-helper.git
cd job-helper
uv sync
apm install --frozen
cp .env.example .env
```

Rellena `GITHUB_TOKEN` en `.env`. La lista diaria, el borrado de ofertas y el chat necesitan además `AI_API_KEY` y `AI_CHAT_MODEL` (ver [Variables, Ollama y Qdrant](#variables-ollama-y-qdrant)); la publicación del Excel en Notion, esas dos y las de [Ofertas del Excel y Notion](#ofertas-del-excel-y-notion). Después ejecuta `/configure-models` en Claude Code.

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

Los ficheros reales viven en la carpeta que dice `PERSONAL_DATA_DIR` en `.env`, relativa a la raíz del proyecto (`.env.example` trae `datos personales`; sin la variable, la raíz). La lista diaria, la publicación del Excel y el CV con la carta leen de ahí `profile.md` y `criteria.yaml`; el CV y la carta leen también `master_cv.md`, `cv_template.tex` y `cover_letter_template.tex` y guardan `voice_corrections.jsonl`. `.gitignore` deja fuera `profile.md`, `criteria.yaml` y la carpeta `datos personales/`, así que `git status` no los muestra. Edita siempre las copias, nunca las plantillas. Ver también [Límites](#límites).

### Cómo se lee `criteria.yaml`

`find_criteria` (`src/job_helper/infrastructure/storage/criteria_file.py`) lee el fichero en UTF-8 y devuelve un `Criteria` del dominio. Si no recibe ruta, lee `criteria.yaml` en el directorio de trabajo. Todas las claves son obligatorias, no hay valores por defecto y una clave desconocida se rechaza. Un fichero ausente, ilegible o de contenido no válido lanza `CriteriaFileError`, con la ruta y el campo en el mensaje (por ejemplo `searches[0].modality`) y sin valores del fichero. Las reglas del dominio, como que los pesos de la rúbrica sumen 100, fallan con su propio `DomainError`. `FileProfileSource` lee `profile.md` en UTF-8 como texto. Las secciones del perfil se reconocen por su encabezado Markdown (`extract_matter_text`).

Claves que fijan el contrato de la plantilla:

- `accepted_languages` (primer nivel, obligatorio): idiomas que la oferta puede exigir sin descartarse. Es la fuente del filtro de idioma.
- `must_mention` (primer nivel, obligatorio): `exclude_offer` descarta la oferta con la regla `must_mention` si tiene descripción y ni el título ni la descripción contienen ninguno como palabra completa. Una lista vacía desactiva el filtro y una oferta sin descripción no se descarta. Los términos viven solo en `criteria.yaml`; la plantilla trae ejemplos ficticios.
- `modality` en cada búsqueda: un valor (`remote`, `hybrid`, `onsite` o `unknown`) o una lista no vacía de ellos. En `preferences`, `modality` sigue siendo un único valor.
- `exclusions.required_languages`: ya no define los idiomas aceptados. La plantilla lo deja vacío.

- `preferences.desired_seniority` (obligatorio): `junior`, `mid` o `senior`. La plantilla trae `mid`.

Si ya tienes un `criteria.yaml`, añade `accepted_languages`, `must_mention` (con `must_mention: []` el filtro no actúa) y `preferences.desired_seniority`, y vacía `exclusions.required_languages`. Sin `accepted_languages`, `must_mention` o `preferences.desired_seniority`, `find_criteria` falla con `content_invalid` y el nombre del campo; `exclusions.required_languages` se vacía.

## Sesión de Chrome y freno

La sesión usa Chrome instalado en tu ordenador con un perfil dedicado en `.job-helper/chrome-profile`, fuera de git. Esa ruta y `data/chrome-port` salen de la raíz del proyecto, no del directorio de trabajo, así que no se crea nada en `notebooks/`. `ChromeSession` no tiene rutas por defecto: recibe `profile_dir` y `data_dir` de `job_helper.bootstrap`. `first_login` localiza la raíz con `find_project_root` (`bootstrap/project_root.py`), que sube desde el módulo hasta el primer directorio con `pyproject.toml` y, si no lo encuentra, lanza `ProjectRootError` con un mensaje fijo. En `list_daily_shortlist`, la raíz es el padre de `data_dir`. `ChromeSession` lanza Chrome con el puerto de depuración solo en `127.0.0.1`, conecta por CDP y comprueba que `navigator.webdriver` no está activo y que existe la cookie `li_at`. Si falta Chrome, el proceso muere o no hay sesión iniciada, lanza `ChromeSessionError` sin rutas ni valores en el mensaje. Su `reason` es uno de `chrome_not_found`, `process_exited`, `port_unavailable`, `cdp_failed`, `event_loop`, `webdriver_detected`, `session_missing` y `search_failed`. `search_failed`: no se pudo vaciar, escribir o enviar la búsqueda (ver [Recolección de ofertas](#recolección-de-ofertas)). `event_loop`: `PlaywrightCdpConnector.connect` se llamó dentro de un bucle de `asyncio` en marcha en su hilo; falla en el primer intento, sin reintentos, y deja Chrome terminado y `data/chrome-port` borrado.

### Primer login

Antes de la primera ejecución, inicia sesión en LinkedIn a mano en el perfil dedicado:

```bash
uv run job-helper-first-login
```

Se abre Chrome visible con ese perfil, sin puerto de depuración y sin automatización. Inicia sesión y cierra Chrome: el comando termina cuando se cierra. La sesión queda en el perfil para las ejecuciones siguientes.

### Freno y bloqueo

`RunBrake` mira cada página que visita la ejecución: la URL, el título y las URLs de los iframes visibles (`BrowserPage.frame_urls`). Si detecta un CAPTCHA, actividad inusual o el cierre de sesión, escribe `data/run-block`, añade el registro de la ejecución y lanza `RiskDetectedError`. Mientras `data/run-block` exista, una ejecución nueva falla con `RunBlockedError`.

Un iframe cuenta como CAPTCHA si su URL contiene `/checkpoint`, `captcha` o `uc=scraping`, sin distinguir mayúsculas. Los iframes de telemetría conocida (`li.protechts.net`, `cs.ns1p.net`, `merchantpool1.linkedin.com` y `www.google.com/recaptcha/enterprise/anchor`) se descartan antes y nunca frenan. `uc=scraping` también es marcador de CAPTCHA en la URL de la página y en su título. Leer los iframes no navega ni hace clic en ellos. Sus URLs llevan identificadores de sesión: solo viven en memoria durante la observación y no llegan a `data/run-block`, a `runs.jsonl` ni a ningún mensaje.

Ante un `RiskDetectedError`, la lista diaria deja Chrome abierto en la página de la señal (`ChromeSession.keep_open`): suelta la conexión de Playwright, no termina el proceso y borra `data/chrome-port`. Con cualquier otro fallo, o al terminar bien, cierra Chrome como siempre. Para reanudar:

1. Resuelve la verificación en la ventana de Chrome que quedó abierta.
2. Cierra Chrome del todo. Es obligatorio: un Chrome vivo con el mismo perfil impide lanzar el siguiente y la ejecución siguiente falla al conectar.
3. Borra el bloqueo a mano:

   ```bash
   rm data/run-block
   ```

4. Vuelve a ejecutar.

Ningún código borra `data/run-block`. El mensaje que muestra el notebook ante un riesgo lleva estos pasos.

### Qué guarda `data/`

| Fichero | Contenido |
| --- | --- |
| `chrome-port` | Puerto de depuración de la sesión en curso. Se borra al cerrarla o al dejar Chrome abierto ante un riesgo |
| `run-block` | Señal que frenó la ejecución y su fecha |
| `runs.jsonl` | Una línea por ejecución (también las de la lista diaria): inicio y fin, páginas visitadas, límites, señal y resultado |
| `offer-state.sqlite` | Estado de cada oferta (`visto`, `rechazado`, `aplicado`) con su fecha |
| `offer-catalog.sqlite` | Catálogo de las ofertas puntuadas: ID, título, empresa, URL, modalidad, salario, descripción, subpuntuaciones, total, habilidades con su cobertura y fecha de visto (`saved_at`). Sin `hiring_contact` |
| `publish-offers.out.log`, `publish-offers.err.log` | Salida de la ejecución programada de `job-helper-publish-offers`: solo recuentos y, si falla, un mensaje fijo; los errores de lectura de `criteria.yaml` y `profile.md` nombran la ruta de esos ficheros, no datos de ofertas; un error no capturado fuera de `publish_offers` (por ejemplo de `uv`) iría con su traza a `data/publish-offers.err.log`, que puede incluir rutas pero no el token ni datos de oferta. Los crea `job-helper-schedule-offers` al escribir el plist; se conservan hasta que los borras tú |
| `mem0-qdrant/` | Datos del Qdrant de la memoria semántica (vectores y descripciones) |
| `mem0_history.db`, `mem0/` | Historial y configuración de Mem0 |

Las URLs del log no llevan consulta ni fragmento. Solo se conservan completas las rutas `/jobs/search/` y `/jobs/view/<id>` con un id numérico, sin distinguir mayúsculas; cualquier otra ruta se reduce a su primer segmento (`/in/`, `/company/`, `/login/`; un id no numérico de `/jobs/view/` queda en `/jobs/`), así que no queda el alias ni el identificador de ninguna persona o empresa. `run-block`, `runs.jsonl` y `offer-state.sqlite` se conservan hasta que los borras tú; no hay borrado automático. Las descripciones, los vectores y el catálogo siguen los plazos de [Plazos y borrado manual](#plazos-y-borrado-manual). `data/` y `.job-helper/` están fuera de git.

## Recolección de ofertas

`LinkedInOfferSource` (`src/job_helper/infrastructure/browser/linkedin_offer_source.py`) cumple el puerto `OfferSource`: recibe los `Criteria` y los IDs ya vistos y devuelve las ofertas que superan el segundo filtro, en orden, con el presupuesto final. Navega con `goto`, hace scroll y lee el HTML. En LinkedIn solo actúa sobre el cuadro de búsqueda: lo vacía, escribe la frase de la búsqueda y la envía; no hace clic, no aplica a ofertas, no envía mensajes, no inicia sesión y no visita perfiles.

- **Destinos de búsqueda:** `build_search_targets` crea un destino por cada búsqueda de `criteria.yaml`, en orden y sin repetidos, con una URL de `https://www.linkedin.com/jobs/search/` y la frase que se escribe. La URL no lleva `keywords`: `location` sale de `locations`, unidas con ` OR `; `f_TPR` sale de `posted_within` (sin el prefijo `f_TPR=`) y `f_WT` de `modalities` (`onsite` es 1, `remote` es 2, `hybrid` es 3 y `unknown` no aporta código). Un parámetro sin valor se omite. Los idiomas aceptados no generan parámetro: se filtran después con `exclude_offer`. El 2026-12-06 se observó que LinkedIn redirige esa URL a `/jobs/search-results/`, restaura la búsqueda anterior y descarta `location` y `f_WT`, y que al enviar la búsqueda la URL solo conserva `keywords`. Por eso los criterios van también en la frase.
- **Frase de búsqueda:** es una frase en español, en lenguaje natural, con los `roles`, `locations`, `modality` y `posted_within` de esa búsqueda; no usa ` OR `, y nada más del perfil ni de `criteria.yaml` se escribe en LinkedIn. La modalidad se escribe como «en remoto», «híbrido» o «presencial». La antigüedad `r<segundos>`, con o sin `f_TPR=`, se dice en días si son varios días exactos y, si no, en horas redondeadas hacia arriba. La modalidad `unknown`, un valor vacío y una antigüedad con otro formato o de cero segundos no aportan texto. Si ningún criterio aporta, no se vacía, escribe ni envía nada.
- **Por búsqueda:** abre la URL y consulta el freno con la URL y el título reales. Si hay frase, vacía el cuadro de búsqueda, que llega con la búsqueda anterior, y la escribe un carácter cada vez, con una pausa de `HumanPacer` entre carácter y carácter (de 0,05 a 0,25 segundos), la envía con Enter y vuelve a consultar el freno en la página de resultados. Después espera, hace scroll por pasos con pausas de `HumanPacer` (5 pasos de 800 píxeles por defecto, configurables en el constructor) y extrae las tarjetas del HTML.
- **Cuadro de búsqueda:** se localiza por el placeholder del buscador semántico («Describe el empleo…» o «Describe the job…») o, como alternativa, por el rol `combobox` y el nombre accesible del cuadro anterior, en español o inglés. Se vacía rellenándolo con texto vacío, sin clic. Cualquier fallo al vaciar, escribir o enviar (el cuadro no aparece o la página de resultados no carga a tiempo) sale como `ChromeSessionError` con `reason` `search_failed`, mensaje fijo y sin la causa encadenada, para que ni el HTML de la página ni las palabras buscadas lleguen a la traza; la recolección para. No está verificado contra una página real de LinkedIn que la búsqueda con la frase devuelva varias ofertas ni que LinkedIn aplique sus criterios.
- **Tarjetas:** de cada una salen ID, título, empresa, ubicación, modalidad y la URL `/jobs/view/<id>`, sin depender de clases CSS.
  - **Buscador semántico:** hay una tarjeta por cada ID numérico en `componentkey="job-card-component-ref-<id>"`, sin repetir y en el orden del documento. El título sale del `aria-label` del botón de descartar (`Descartar … «TÍTULO»`, solo en español) o, sin él, de la primera línea visible; sin título, la tarjeta se omite. Empresa y ubicación son las líneas siguientes distintas del título. Una modalidad entre paréntesis al final de la ubicación, como «Madrid (Híbrido)», pasa a la modalidad de la oferta; sin ella, la modalidad es `unknown`.
  - **Enlaces:** una página sin esos elementos se lee por sus enlaces `/jobs/view/<id>`, con la modalidad `unknown`.
- **Por oferta:**
  - **Descarte previo:** salta las tarjetas con un ID ya visto (los de entrada o los procesados antes en la ejecución) y las que descarta `exclude_card`, que solo aplica `exclusions.title_words` al título y `exclusions.companies` a la empresa; ninguna consume apertura. El resto de exclusiones espera al segundo filtro.
  - **Extracción:** abre el resto, consulta el freno, hace el mismo scroll por pasos que la búsqueda (espera inicial, pasos y pausas de `HumanPacer`, sin cambiar topes ni presupuesto), extrae del detalle la descripción (sección «Acerca del empleo», «About the job», «Descripción» o «Description»), el contacto (`hiring_contact`, sección «Conoce al equipo de contratación» o «Meet the hiring team»), la modalidad, la ubicación, las señales de confianza de la empresa y su tamaño, y espera un tiempo de lectura calculado con la descripción extraída (`reading_time`).
  - **Encabezados:** las secciones se reconocen por el texto de sus encabezados, en español o inglés, sin mayúsculas ni tildes; el encabezado decide la sección aunque el texto esté en otro idioma, un encabezado no reconocido, como el de la promoción de Premium, cierra la sección anterior, y la primera línea visible dentro de un `footer`, `nav` o `aside` también la cierra.
  - **Modalidad:** es la primera línea visible fuera de esas secciones que sea «en remoto», «remoto», «remote» (`remote`), «híbrido», «hybrid» (`hybrid`), «presencial», «on-site» u «onsite» (`onsite`); «híbrido» no está verificado contra una página real. Sin coincidencia, la oferta conserva la modalidad de la tarjeta; con valor, la del detalle la sustituye.
  - **Ubicación:** entre las líneas anteriores a la primera de solicitudes («N solicitudes», «N applicants» y equivalentes), es la línea inmediatamente anterior al primer separador (línea sin letras ni cifras, como «·»); si el primer separador va antes de cualquier texto, no hay línea de ubicación y queda vacía; sin separador, la última línea con letra o cifra. Sin coincidencia, el campo queda vacío y la oferta conserva el dato de la tarjeta; con valor, el del detalle sustituye al de la tarjeta.
  - **Tamaño de empresa:** «N empleados» y «N+ empleados» dan el tamaño `(N, N)` y la señal `employee_count`. La sección «Acerca de la empresa» (tamaño) aparece al hacer scroll, verificado contra páginas reales de LinkedIn. El equipo de contratación y las señales `verified_page`, `company_age`, `recruitment_agency_or_consultancy` y `repost` solo se leen si la página las muestra, y no se verificaron con una página que las traiga.
  - **Segundo filtro:** con la descripción y el detalle aplica todas las reglas de exclusión (`exclude_offer`): la oferta excluida no se emite, pero su apertura ya está contada.
- **Topes duros:** `cap_limits` limita `limits` a 3 búsquedas, 30 ofertas abiertas y 3 perfiles visitados, aunque `criteria.yaml` pida más; un valor negativo vale 0, y uno menor que el tope no cambia. La recolección no abre más de lo que fija el presupuesto.
- **Freno:** cada página pasa por `RunBrake` antes del scroll y de la extracción. Pasa también las URLs de los iframes visibles. Con una señal se para todo y `RiskDetectedError` o `RunBlockedError` suben sin silenciarse. Los fallos al vaciar, escribir o enviar la búsqueda salen como `search_failed`; el resto de fallos técnicos de la página suben tal cual. La fuente no añade texto de la página a ningún error.

### Aviso a las personas reclutadoras

La recolección lee de cada oferta el nombre y el cargo de las personas reclutadoras (`hiring_contact`), que son datos personales de terceros.

- **Responsable:** yo, la persona que usa y mantiene este proyecto.
- **Finalidad:** mostrarme el contacto de las ofertas que decido abrir, dentro de mi búsqueda de empleo.
- **Base:** interés legítimo en mi búsqueda de empleo (RGPD 6.1.f).
- **Conservación de `hiring_contact`:** solo vive en memoria durante la ejecución. No se escribe en disco, ni en el log, ni en mensajes de error, y no se envía a ningún servicio.
- **Descripción de la oferta:** puede nombrar a personas reclutadoras, también la del Excel, que redacta otro agente. Se envía a Groq, fuera de tu ordenador y del Espacio Económico Europeo, para juzgar la cobertura de sus habilidades (ver [Qué sale de tu ordenador](#qué-sale-de-tu-ordenador)). En las ofertas de LinkedIn, su embedding se calcula en local con Ollama, y la descripción se guarda en Qdrant, en el historial de Mem0 y en el catálogo local. En las del Excel, `build_publish_offers` no usa la memoria semántica: la descripción solo se guarda en el catálogo local, sin Qdrant ni Mem0. La descripción conserva 30 días de uso y 5 años bloqueada, y después se suprime con el borrado manual (ver [Plazos y borrado manual](#plazos-y-borrado-manual)). El chat no envía la descripción; los campos que sí envía están en [Qué sale de tu ordenador en el chat](#qué-sale-de-tu-ordenador-en-el-chat).
- **Derechos:** de `hiring_contact` no queda copia. Si una descripción guardada te nombra, puedes dirigirte a mí como responsable del repositorio para acceder a ella, rectificarla o que la suprima.

## Lista diaria y memoria

`build_daily_shortlist_service` (en `job_helper.bootstrap`) monta el caso de uso `build_daily_shortlist`. El caso de uso:

- Lee `profile.md` y `criteria.yaml`.
- Recoge ofertas y descarta las que ya conoce por su estado (`visto`, `rechazado` o `aplicado`).
- Pide a Groq qué habilidades exige cada oferta nueva y si tu stack las cubre. Envía título, descripción y el texto de «Dominado» y «En aprendizaje», sin «Qué busco» ni el resto del perfil.
- Las puntúa de 0 a 100 con reglas fijas, de forma determinista a partir de ese juicio guardado.
- Devuelve como máximo cinco con su total, sus seis subpuntuaciones y sus señales de confianza. Una lista vacía no es un error.

`stack_fit` es el porcentaje ponderado de las habilidades de la oferta que cubre tu stack, según el juicio guardado del modelo:

- Cada habilidad pesa `MASTERED_WEIGHT` si el juicio es cobertura completa (`full`), `LEARNING_WEIGHT` si es parcial (`partial`) y 0 si no la cubre (`none`). La cuenta se hace en local, sin IA.
- El juicio distingue requisito de valorable (`required`): `false` cuando la oferta dice «se valorará», «deseable», «plus» o equivalente, `true` en el resto. Una valorable cubierta pesa igual que un requisito y cuenta en el denominador; una valorable `none` no penaliza y no cuenta. Con todas las habilidades como requisito, el resultado es el mismo que sin esta distinción.
- Una oferta sin habilidades, o con solo valorables `none`, vale 50, el valor neutro.
- La lista de habilidades se normaliza (sin vacías ni repetidas, máximo 30).

Si Groq falla, la lista termina con un error de extracción de mensaje fijo y no guarda ni marca ninguna oferta como `visto`: la siguiente ejecución las recoge de nuevo. Si Ollama no responde o falta el modelo de embeddings, la memoria falla con un mensaje fijo, no se marca como `visto` la oferta que no se pudo guardar y el proyecto no descarga ningún modelo.

Recibe la página de Chrome ya abierta, las rutas, `data_dir` y los ajustes de IA: no lee `.env` ni el entorno, y quien lo llama abre y cierra Chrome.

La memoria semántica guarda en Mem0 el perfil (reemplaza la copia anterior) y, de cada oferta puntuada (haya o no entrado en la lista), su ID, título, empresa, URL, descripción, total y la fecha `saved_at`. Guarda también cada una en el catálogo local (`data/offer-catalog.sqlite`), con el juicio de cobertura de sus habilidades (columna `skill_coverage`, que guarda `skill`, `coverage` y `required`, y los nombres en `technologies`; las filas guardadas sin `required` se leen como requisito, sin migración; un catálogo anterior se actualiza al guardar y sus filas se leen con lista vacía); una oferta ya guardada se reemplaza y las vistas antes de este cambio no entran. Después marca `visto` cada una. Mem0 se llama sin inferencia: no extrae hechos y la lista no lee la memoria de ofertas.

### Qué sale de tu ordenador

El único servicio externo que recibe datos para un modelo es Groq (API compatible con OpenAI, `https://api.groq.com/openai/v1`). Para juzgar la cobertura de las habilidades recibe el título y la descripción de cada oferta nueva y el texto de «Dominado» y «En aprendizaje» de tu perfil, sin «Qué busco» ni el resto. Lo que recibe del chat está en [Qué sale de tu ordenador en el chat](#qué-sale-de-tu-ordenador-en-el-chat) y lo que recibe el CV con la carta, en [Qué sale de tu ordenador con el CV y la carta](#qué-sale-de-tu-ordenador-con-el-cv-y-la-carta). No recibe `hiring_contact`, la sesión de LinkedIn ni el contenido de `data/` fuera de esos campos.

Los embeddings se calculan con Ollama en tu ordenador: el texto del perfil y de las ofertas que se convierten en vectores no sale de él. La configuración exige que Ollama y Qdrant estén en `127.0.0.1` o `localhost`, y sus clientes ignoran los proxies del entorno.

Groq trata esos datos como encargado y necesita contrato de encargo. El envío es una transferencia fuera del Espacio Económico Europeo: Groq declara almacenar en Estados Unidos. El contrato, los subencargados, la conservación, el entrenamiento y las garantías de la transferencia están pendientes: verifícalos antes de usar datos reales.

### Variables, Ollama y Qdrant

| Variable | Uso |
| --- | --- |
| `AI_API_KEY` | Clave de Groq. Es un secreto: va solo en `.env` |
| `AI_CHAT_MODEL` | Modelo de Groq para el juicio de cobertura y el chat. Obligatorio y sin valor por defecto; `.env.example` trae un ejemplo |

La URL de Groq es fija en el código. `AI_BASE_URL` y `ANTHROPIC_MODEL` ya no se leen: si tu `.env` viene de una versión anterior, pon en `AI_API_KEY` la clave de Groq y en `AI_CHAT_MODEL` un modelo suyo.

Cada petición a Groq espera como máximo 60 segundos. Si Groq responde con un límite de uso (429), la petición espera lo que indique `retry-after` (10 segundos si no lo indica, 60 como máximo) y se reintenta hasta 5 veces, así que un lote grande puede tardar. Otro fallo no se reintenta. Si el límite no se recupera, la ejecución termina en error.

Los embeddings usan Ollama en `127.0.0.1:11434` con el modelo `qwen3-embedding:0.6b` (1024 dimensiones). Instala [Ollama](https://ollama.com/), déjalo en marcha y descarga el modelo una vez:

```bash
ollama pull qwen3-embedding:0.6b
```

Ollama se usa solo para embeddings.

Los vectores van a un Qdrant propio en `127.0.0.1:6334`, separado del Qdrant del RAG de documentación. Arráncalo con los datos en `data/mem0-qdrant`:

```bash
docker run -d -p 127.0.0.1:6334:6333 -v "$PWD/data/mem0-qdrant:/qdrant/storage" qdrant/qdrant
```

El volumen es obligatorio: sin él los vectores quedan fuera de `data/` y de la carpeta que este proyecto ignora en git. Mem0 guarda su historial en `data/mem0_history.db` y su configuración en `data/mem0/`, y la telemetría de Mem0 queda desactivada. La configuración se valida antes de abrir LinkedIn o guardar nada; un error nombra la variable o el campo, nunca su valor.

La memoria guarda en la colección `job_helper_qwen3`. Si vienes de una versión anterior, la colección `job_helper` conserva las ofertas y el perfil que se guardaron en ella. No recibe nada nuevo y sus ofertas no se copian a la nueva. El borrado manual también suprime de ella las ofertas con el plazo vencido, y la lista diaria retira su copia del perfil al guardarlo.

### Plazos y borrado manual

- A los 30 días de `saved_at`, una oferta queda bloqueada: se conserva solo por obligación de conservación y el flujo normal no la usa.
- Pasados 5 años de bloqueo, se suprime: se borran su vector de Qdrant (también en la colección anterior), su historial en Mem0 y su fila del catálogo. El perfil y las ofertas recientes o bloqueadas se conservan.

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

Ejecútalo con las variables cargadas y Qdrant en marcha, por ejemplo con `uv run --env-file .env python purge.py`. Devuelve cuántas ofertas suprimió de la memoria; el catálogo se limpia con el mismo criterio. Una oferta sin `saved_at` legible no se borra. Si se interrumpe, repetirlo es seguro.

### Notebook

`list_daily_shortlist(environ=, profile_path=, criteria_path=, data_dir=)` (en `job_helper.bootstrap`) valida la configuración de Groq, Qdrant y Ollama, abre Chrome, ejecuta la lista y cierra la sesión, salvo ante un riesgo: con `RiskDetectedError` deja Chrome abierto y el mensaje de `DailyShortlistError` añade los pasos de recuperación (ver [Freno y bloqueo](#freno-y-bloqueo)). Sigue siendo síncrona, pero ejecuta la sesión, la recogida y el cierre en un hilo propio sin bucle `asyncio`: así Playwright síncrono funciona dentro del kernel de Jupyter. Las rutas de Chrome salen del padre de `data_dir`, que debe ser `<raíz>/data`. Todo fallo sale como `DailyShortlistError` con un mensaje seguro; los errores desconocidos llevan un texto genérico, sin causa ni valores.

Para usar `notebooks/daily_shortlist.ipynb`: carga el `.env` antes de arrancar Jupyter (`uv run --env-file .env jupyter lab`), con Qdrant levantado, Ollama en marcha y la sesión de LinkedIn iniciada, y ejecuta las celdas en orden. Muestra hasta cinco ofertas con sus seis subpuntuaciones, el total y las señales de confianza. No se ejecuta solo y se guarda sin salidas. Si el freno salta, por ejemplo con la sesión cerrada o una verificación, muestra el mensaje con los pasos de recuperación, deja Chrome abierto y crea `data/run-block`: resuelve la verificación, cierra Chrome, borra `data/run-block` y vuelve a ejecutar.

## Ofertas del Excel y Notion

`job-helper-publish-offers` lee las ofertas de un Excel local, las puntúa con la misma rúbrica que la lista diaria y publica en una base de Notion todas las nuevas que superan `fit_threshold` de `criteria.yaml`, sin tope por ejecución. No abre LinkedIn ni Chrome y no necesita Qdrant, Ollama ni Mem0: solo `profile.md`, `criteria.yaml`, Groq y Notion. La lista diaria de LinkedIn no cambia y conserva su tope de cinco (`SHORTLIST_SIZE`).

### El Excel

Otro agente deja cada día `Ofertas_AI.xlsx`; la ruta va en `OFFERS_XLSX_PATH`. `ExcelOfferSource` (`src/job_helper/infrastructure/sources/excel_offer_source.py`) lo lee así:

- **Hojas:** `Ofertas` y `Descripciones`, unidas por la URL del enlace, no por el rango. Una oferta sin fila en `Descripciones` se puntúa con sus herramientas, su experiencia y sus funciones principales, y la nota de la publicación dice «sin descripción detallada».
- **Cabeceras:** se localizan por su nombre en las primeras filas de cada hoja, no por posición ni por número de fila. Las obligatorias están en `REQUIRED_HEADERS` de ese fichero; si falta una hoja o una cabecera, `OffersFileError` nombra la hoja o la cabecera, sin contenido de celdas.
- **URL:** sale del texto de la fórmula `=HYPERLINK("url", …)`. Una fila sin URL legible se omite y se cuenta como omitida. Con dos filas con la misma URL canónica, vale la primera.
- **Libro abierto:** el lector solo lee, sin escribir ni bloquear el libro, y funciona con el libro abierto en Excel. Nunca lee el fichero de bloqueo `~$…`: si `OFFERS_XLSX_PATH` apunta a uno, falla con `OffersFileError` (`lock_file`). `.gitignore` ignora `Ofertas_AI.xlsx` y `~$*`.
- **Puntos del otro agente:** no se leen.
- **Descripción para Groq:** la descripción detallada, los requisitos y barreras y las condiciones de `Descripciones`, más las herramientas y la experiencia requerida de `Ofertas`. Un texto con español y ruso mezclados no falla.

Se descartan antes de llamar a Groq las ofertas con estado «Cerrada», las que «Fuente y comprobación» marca como consultora o agencia y las que incumplen `criteria.yaml` (`exclude_offer`). Las «Por verificar» pasan y llegan a Notion con la nota «Por verificar». Las descartadas no se guardan ni se marcan como vistas: se vuelven a evaluar en cada ejecución, sin coste de Groq. Las que sí se puntúan van al catálogo local y, si no superan el umbral, se marcan `visto`. Una oferta de LinkedIn del Excel se identifica por su ID numérico, así que no se repite con una que ya estuviera en el catálogo; las demás, por su URL canónica.

### La integración de Notion

1. Crea una integración interna en Notion y copia su token de integración a `NOTION_API_TOKEN` en `.env`. Dale solo las capacidades de leer contenido e insertar contenido.
2. Comparte con esa integración la base de destino desde Notion. Sin compartirla, Notion responde con un error de autorización.
3. Copia el ID del **data source** de la base, no el de la página ni el de la base, a `NOTION_SHORTLIST_DATA_SOURCE_ID`.
4. Crea a mano en la base la propiedad de texto «Nota». Es un requisito previo: el código no cambia el esquema de la base. Antes de publicar lee el esquema y, si «Nota» falta o no es de texto, no crea nada y falla con `missing_property`.

La base necesita estas propiedades, con su nombre exacto (la fuente de verdad es `_entry_properties` en `src/job_helper/infrastructure/notion/notion_api_publisher.py`):

| Propiedad | Tipo | Contenido |
| --- | --- | --- |
| Oferta | título | Título de la oferta |
| Clave | texto | `fecha:fuente:id`, solo para consulta humana; no se usa para buscar |
| Empresa, Ubicación | texto | Empresa y ubicación (la ubicación solo si hay) |
| Fecha | fecha | Día de la ejecución |
| URL | URL | Enlace de la oferta; de él depende que no se dupliquen filas |
| Posición | número | Lugar por total entre todas las elegidas de la ejecución; 1 es la mejor |
| Puntuación | número | Total |
| Stack, Seniority, Modalidad y ubicación, Salario, Confianza empresa, Tamaño empresa | número | Las seis subpuntuaciones |
| Estado | select | Siempre `nuevo` |
| Fuente | select | `LinkedIn` o `Web` |
| Modalidad | select | `remote`, `hybrid`, `onsite` o `unknown` |
| Señales | multi-select | Solo las señales de confianza presentes; con el Excel, lo habitual es ninguna |
| Nota | texto | «Por verificar» y «sin descripción detallada», unidas con «; »; sin nota, no se envía |

El código no cambia el esquema ni amplía los select. A Notion no van la descripción, el perfil ni el contacto. El adaptador solo lee el esquema, consulta por URL y crea páginas: nunca edita ni borra. Si la consulta por URL encuentra la fila, no la vuelve a crear, aunque sea de otro día. Si falla a mitad, las ofertas de los lotes ya publicados quedan como `visto` y la siguiente ejecución encuentra por URL las filas creadas del lote que falló.

### Variables y comando

| Variable | Uso |
| --- | --- |
| `OFFERS_XLSX_PATH` | Ruta de `Ofertas_AI.xlsx` |
| `NOTION_API_TOKEN` | Token de la integración. Es un secreto: va solo en `.env` |
| `NOTION_SHORTLIST_DATA_SOURCE_ID` | ID del data source de la base de destino |
| `NOTION_PUBLISH_TIMEOUT_SECONDS` | Opcional: tiempo máximo por petición, en segundos. Vacía, usa 30; un valor no numérico o no positivo es un error |

Además, `AI_API_KEY` y `AI_CHAT_MODEL` para Groq. `.env.example` lista todos los nombres sin valor.

```bash
uv run --env-file .env job-helper-publish-offers
```

Escribe solo recuentos: leídas, omitidas, descartadas por regla, puntuadas, publicadas y ya presentes. Sale con 0 si termina, también sin ofertas que publicar, y con 1 y un mensaje fijo si falla. El mensaje nombra la variable ausente o no válida sin su valor. Un error de publicación lleva un `reason`; los `reason` y su mensaje están en `PUBLISH_ERROR_MESSAGES` (`src/job_helper/application/shortlist_publisher.py`). Ninguna salida ni error lleva el token, títulos, URL, el ID del data source ni cuerpos de respuesta de Notion. Cada petición espera como máximo `NOTION_PUBLISH_TIMEOUT_SECONDS`; un 429 se reintenta hasta tres veces con la espera que indica `Retry-After`, y un 5xx se reintenta solo al leer, nunca al crear.

### Programación con `launchd`

```bash
uv run job-helper-schedule-offers
```

Genera el plist de usuario de `launchd` y lo escribe en `~/Library/LaunchAgents/`, o en la carpeta de `--output-dir`. No sobrescribe uno existente salvo con `--force`. Programa `job-helper-publish-offers` a las 10:30, hora local, con la raíz del proyecto como directorio de trabajo y la ruta absoluta de `uv`; si el Mac duerme a esa hora, corre al despertar. El token no entra en el plist: `uv run --env-file .env` lee el `.env` del proyecto. Los logs van a `data/publish-offers.out.log` y `data/publish-offers.err.log`.

El comando no ejecuta `launchctl`: muestra los comandos y los ejecutas tú.

```bash
launchctl bootstrap gui/<uid> <ruta del plist>
launchctl bootout gui/<uid>/<etiqueta>
```

El primero carga el agente; el segundo lo descarga. El comando imprime el `<uid>`, la ruta y la etiqueta ya rellenados. La programación lanza una sola ejecución cada vez: no lances dos a la vez, porque la consulta y la creación no son atómicas y dos ejecuciones simultáneas pueden duplicar una fila.

### Filas acumuladas y qué sale de tu ordenador

Sin tope por ejecución y sin plazo automático, las filas de Notion se acumulan hasta que las borras tú a mano en Notion. Ni `build_purge_old_offers` ni otro código las borra.

Hacia Groq va la descripción del Excel (ver arriba) con el título y el texto de «Dominado» y «En aprendizaje» del perfil; sus condiciones están en [Qué sale de tu ordenador](#qué-sale-de-tu-ordenador). Hacia Notion van los campos de la tabla anterior, directamente por su API y por HTTPS, sin pasar por ningún otro servicio. Notion trata esos datos como encargado y también necesita contrato de encargo; el envío puede ser una transferencia fuera del Espacio Económico Europeo. Antes de usar datos reales, te quedan estos pendientes, que ni el código ni los agentes comprueban:

- Revisar el contrato de encargo (DPA) de Groq y el de Notion para tu plan.
- Comprobar en la lista oficial del EU-US Data Privacy Framework si Groq y Notion están certificados.
- Si alguno no lo está, exigir cláusulas tipo (RGPD 46.2.c) en su contrato.

La evaluación de impacto sigue pendiente: [docs/dpia.md](docs/dpia.md).

## Chat de ofertas

`notebooks/offer_chat.ipynb` responde preguntas en lenguaje natural sobre las ofertas ya guardadas, por ejemplo «dame ofertas de este mes con N8N». Solo lee el catálogo local: no abre LinkedIn ni gasta el presupuesto de búsquedas, y no escribe estado ni memoria. El catálogo empieza vacío y lo llenan la lista diaria y la publicación del Excel (`job-helper-publish-offers`); las ofertas vistas antes de este cambio no están.

Cómo responde:

- El modelo de Groq interpreta la pregunta y devuelve un periodo (`today`, `this_week`, `this_month`, `last_7_days`, `last_30_days` o `any`) y una lista de términos. El código valida esa salida; si no tiene ese formato, falla con `query.invalid`.
- El código, sin modelo, filtra por periodo (con la fecha de visto), descarta las ofertas bloqueadas por el plazo de 30 días y exige cada término como palabra completa en el título o la descripción, sin distinguir mayúsculas ni tildes. Ordena por total, luego por fecha de visto más reciente y luego por ID, y muestra como máximo 5.
- Cada oferta lleva título, empresa, total y URL del catálogo y una frase de por qué encaja que redacta el modelo. Debajo va un resumen: el código cuenta ofertas, empresas, modalidades y rango salarial de todas las coincidencias, y el modelo redacta el texto. Sin coincidencias, el notebook lo avisa y no llama al modelo para redactar.
- La pregunta tiene un máximo de 500 caracteres.

Configuración: pon `AI_API_KEY` y `AI_CHAT_MODEL` en `.env` (ver [Variables, Ollama y Qdrant](#variables-ollama-y-qdrant), con el tiempo de espera y los reintentos). Arranca con `uv run --env-file .env jupyter lab` y ejecuta las celdas en orden; no hace falta Chrome, Qdrant ni Ollama. `find_offers` (en `job_helper.bootstrap`) valida la configuración y convierte todo fallo en `FindOffersError` con un mensaje seguro. El notebook se guarda sin salidas.

### Qué sale de tu ordenador en el chat

El chat envía datos a Groq, fuera de tu ordenador y del Espacio Económico Europeo. El modelo recibe solo esto:

- Para interpretar: la pregunta y la fecha de hoy.
- Para redactar: la pregunta y, por cada oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, más los hechos del resumen.

El chat nunca envía descripciones, URL, `hiring_contact` ni el perfil. El juicio de cobertura guardado tampoco forma parte del envío. El modelo no tiene herramientas ejecutables ni acceso a ficheros, y su salida solo se muestra: no se ejecuta ni se escribe en disco. Si da una frase para un ID que no se mostró, se descarta.

Las condiciones de Groq para este envío están pendientes de verificar (ver [Qué sale de tu ordenador](#qué-sale-de-tu-ordenador)).

No incluyas datos personales de terceros en la pregunta, como nombres de personas reclutadoras. El uso previsto son tecnologías y periodos. El notebook lo avisa junto a la celda de la pregunta, y el código no analiza la pregunta en busca de datos personales.

Cada respuesta que muestra el notebook lleva la marca «Texto generado por un modelo de IA (Groq)». Un fallo no la lleva, porque no muestra texto del modelo. Qué dice sobre el AI Act está en [docs/ai-act.md](docs/ai-act.md).

## CV y carta de una oferta

`notebooks/cv_cover_letter.ipynb` prepara el CV adaptado y la carta de presentación de una oferta del catálogo local. Necesita `master_cv.md`, `cv_template.tex`, `cover_letter_template.tex`, `profile.md` y `criteria.yaml` en `PERSONAL_DATA_DIR`, el catálogo (`data/offer-catalog.sqlite`) y en `.env` `AI_API_KEY`, `AI_CHAT_MODEL`, `CV_EMAIL` y `CV_PHONE`. No abre LinkedIn ni Chrome y no usa Qdrant, Ollama ni Mem0. Arranca con `uv run --env-file .env jupyter lab`, ejecuta las celdas en orden y se guarda sin salidas.

### Cómo se prepara

1. La primera celda lista las ofertas del catálogo cuyo total alcanza el umbral de encaje, de mayor a menor (`list_catalog_offers`, con `select_fit_offers`). El umbral es `limits.fit_threshold` de `criteria.yaml`, el mismo de la lista diaria. Si ninguna lo alcanza, el notebook lo avisa. Pones el identificador en `external_id`.
2. `prepare_application` (en `job_helper.bootstrap`) pide a Groq el CV adaptado y la carta, en inglés, y una segunda llamada revisa el borrador contra las reglas de estilo. El modelo devuelve texto estructurado (resumen, grupos de habilidades, proyectos, experiencia y estudios para el CV; apertura, relevancia y motivación para la carta), nunca LaTeX; si la respuesta no tiene esa forma, falla. El código convierte ese texto en LaTeX y escapa los caracteres especiales.
3. El código rechaza el texto si trae años o cifras que no están en el cuerpo del CV maestro, el perfil ni los hechos fijados (error de dominio `application.figures_unsupported`). Los hechos que el modelo no puede contradecir (`FIXED_FACTS`) y el límite de afirmaciones (`CLAIM_LIMIT`) están en `src/job_helper/domain/candidate_facts.py`; las reglas de estilo, en `STYLE_RULES` de `application_text.py`.
4. Los documentos se escriben en `output/<external_id>/`: `cv.tex` y `cover_letter.tex`, para pegarlos en Overleaf, y los borradores `cv.draft.tex` y `cover_letter.draft.tex`, con el contacto sin sustituir. La escritura es atómica: un fallo no deja ficheros a medias. Un identificador vacío, `.`, `..` o con rutas se rechaza.

Si ya hay documentos de esa oferta, `prepare_application` no los sobrescribe: devuelve `written=False` y el notebook lo avisa. Pon `replace = True` en la celda de ajustes para reemplazarlos.

### Master y plantillas

`master_cv.md` es la fuente del CV. Su cabecera (contacto, enlaces y ubicación) queda fuera: al modelo solo llega el cuerpo, desde la primera línea `## `. `cv_template.tex` y `cover_letter_template.tex` llevan lo estático (nombre, enlaces, firma) y huecos `%%NOMBRE%%` que se rellenan en una sola pasada. CV: `%%EMAIL%%`, `%%PHONE%%`, `%%SUMMARY%%`, `%%TECHNICAL_SKILLS%%`, `%%PROJECTS%%`, `%%EXPERIENCE%%` y `%%EDUCATION%%`. Carta: `%%CONTACT%%`, `%%DATE%%`, `%%COMPANY_NAME%%`, `%%JOB_TITLE%%`, `%%OPENING%%`, `%%RELEVANCE%%` y `%%MOTIVATION%%`. Si falta una plantilla o un hueco, no se escribe nada.

El email y el teléfono salen de `CV_EMAIL` y `CV_PHONE`; si falta uno, el caso de uso falla con `PlaceholderValueError`, que nombra solo la variable. Se sustituyen en local y no pasan por el modelo; el contacto de la carta se compone en local, con el email como enlace `mailto:`. La fecha de la carta y los nombres de la empresa y el puesto los pone el código. El notebook avisa si, tras rellenar, queda algún hueco sin sustituir.

### Aprendizaje de tu estilo

Edita los `.tex` de `output/<external_id>/` y guárdalos. La última celda llama a `record_correction`, que compara cada `.tex` final con su borrador y, si cambió, guarda el par (borrador, versión final) en `voice_corrections.jsonl`, en `PERSONAL_DATA_DIR`. No llama al modelo. Antes de guardar, devuelve los marcadores donde estaba tu email y tu teléfono, así que el fichero no los contiene. En las siguientes preparaciones, los 3 pares más recientes de cada tipo (CV y carta) van como ejemplos de tu voz, solo con los fragmentos que cambiaron. Sin correcciones registradas, no hay ejemplos.

### Borrado y conservación de los documentos

Borrar la carpeta `output/<external_id>/` suprime el CV, la carta y los borradores de esa oferta. Borrar `voice_corrections.jsonl`, en `PERSONAL_DATA_DIR`, suprime los pares de voz. Ninguno de los dos tiene plazo automático: los borras tú. Los datos de la empresa que salen en los documentos vienen solo de la oferta del catálogo.

### Qué sale de tu ordenador con el CV y la carta

Hacia Groq van el título, la empresa y la descripción de la oferta; el cuerpo del CV maestro, sin su cabecera; las secciones del perfil que lista `PROFILE_HEADINGS` en `build_prepare_application.py`; los hechos, el límite y las reglas de estilo; y los fragmentos que cambiaron en cada corrección (`changed_fragments`). No van el email ni el teléfono, el contacto compuesto, los enlaces de la cabecera del master ni la URL de la oferta. `WriteRequest` no tiene campo para ellos. El texto sale en inglés y se escribe solo en local (`output/`). El resultado se valida y se muestra como texto generado por un modelo; el notebook avisa de ello y de que usa los pares de voz. Las condiciones de Groq siguen pendientes (ver [Qué sale de tu ordenador](#qué-sale-de-tu-ordenador)). Todo fallo sale como `PrepareApplicationError` con un mensaje seguro, sin causa ni textos del CV.

## Cómo se trabaja

El proyecto usa [delivery-workflow](https://github.com/venturars/delivery-workflow) en simple mode: los cambios van en `staging`, una tarea cada vez, y llegan a `main` con una pull request.

## Límites

- Las pausas aleatorias evitan un ritmo de intervalos fijos, pero no se oculta la automatización ante LinkedIn.
- El perfil, los criterios, el CV, los documentos de `output/`, los pares de voz y los resultados se guardan en tu ordenador, fuera de git. Una parte sale hacia Groq (ver [Qué sale de tu ordenador](#qué-sale-de-tu-ordenador), [Qué sale de tu ordenador en el chat](#qué-sale-de-tu-ordenador-en-el-chat) y [Qué sale de tu ordenador con el CV y la carta](#qué-sale-de-tu-ordenador-con-el-cv-y-la-carta)) y, para las ofertas del Excel, otra hacia Notion (ver [Ofertas del Excel y Notion](#ofertas-del-excel-y-notion)). Los embeddings se calculan en local.
- La publicación en Notion solo crea filas: no edita ni borra, no sincroniza el estado de Notion de vuelta y no cambia el esquema de la base. Dos ejecuciones simultáneas pueden duplicar una fila. Los comandos `launchctl` los ejecutas tú.
- No hay comando ni interfaz para marcar ofertas como `rechazado` o `aplicado`, ni para borrar: se usan desde Python. La lista diaria, el chat de ofertas y el CV con la carta se lanzan desde sus notebooks; la publicación del Excel, con `job-helper-publish-offers`. Las respuestas del chat las genera un modelo y pueden equivocarse: comprueba la oferta en su URL.

La organización del código está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
