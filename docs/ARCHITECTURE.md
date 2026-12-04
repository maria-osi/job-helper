# Arquitectura

Referencia para ubicar el código. La recolección multifuente, los filtros, el scoring, el top 5 y la salida de Notion ya tienen código; el estado, la memoria y la presentación siguen previstos.

## Mapa de capas

| Rol | Ruta | Notas |
| --- | --- | --- |
| Presentación | `notebooks/` | Prevista |
| Aplicación | `src/job_helper/application/` | Puertos de ejecución, `OfferSource` y `ShortlistPublisher`; combinación de fuentes, selección y caso de uso diario mínimo |
| Dominio | `src/job_helper/domain/` | Oferta con identidad global, criterios, filtros, scoring, deduplicación, presupuesto, ritmo, riesgo y extracción. Solo biblioteca estándar |
| Infraestructura | `src/job_helper/infrastructure/` | `browser/` (LinkedIn), `sources/` (InfoJobs y ATS), `notion/` (top 5), `storage/` (YAML, bloqueo y log) y cliente HTTP JSON común |
| Shared y Platform | Sin carpeta | Se crean cuando haga falta |
| Raíz de composición | `src/job_helper/composition.py` | Crea sesión, fuentes externas, combinación y publicador de Notion; expone `first_login()` |
| Plantillas locales | `profile.example.md`, `criteria.example.yaml` y `sources.example.yaml` | Las copias sin `.example` no se versionan |
| Pruebas | `tests/` | Árboles paralelos a `src/` (`domain/`, `application/`, `infrastructure/`) y, en la raíz, los tests de fronteras, de `.gitignore` y de plantillas |

## Módulos

- Cómo se reconoce un módulo: hay uno solo, `job_helper`.
- API pública: los casos de uso que entrega `job_helper.composition`.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Solo invoca casos de uso y muestra el resultado |

## Intensidad y organización

- Intensidad: `job_helper` es completa. El dominio tiene reglas de negocio (exclusión, rúbrica, presupuesto, ritmo humano, señales de riesgo) y solo importa la biblioteca estándar.
- Organización: por capa.
- Nombres de archivo: `snake_case.py`.
- Unidades por archivo: un caso de uso o un puerto por archivo. En el dominio, un archivo agrupa las unidades de un mismo concepto.

## Estilo de los casos de uso

Funciones fábrica que reciben sus puertos y devuelven `execute`. No se usan clases, con una excepción: `RunBrake` (R-AGT-03) es una clase con estado, una instancia por ejecución, porque guarda las páginas observadas y la fase de la ejecución entre llamadas.

## Vocabulario de operaciones

Verbos del negocio con los que se nombran casos de uso, métodos, rutas y clientes de API. Antes de nombrar una operación, busca aquí su término; si no está, añádelo.

- Verbos: `find` (leer), `pause` (esperar), `detect` (reconocer), `observe` (registrar), `connect` (abrir), `build` (montar), `extract` (sacar datos), `cap` (acotar), `collect` (recoger), `score` (puntuar), `select` (elegir) y `publish` (publicar).

Ninguna operación tiene todavía caso de uso. Todas son del módulo `job_helper`.

| Operación | Qué significa en el negocio | Capa |
| --- | --- | --- |
| `exclude_offer` | Decide si una oferta se descarta y con qué regla de los criterios | Dominio |
| `deduplicate_offers` | Quita ofertas con una identidad global ya vista o repetida | Dominio |
| `volume_budget` | Presupuesto de volumen: cuenta búsquedas, ofertas abiertas y perfiles visitados (`record_*`) y señala el máximo (`*_limit_reached`) | Dominio |
| `HumanPacer` | Calcula las esperas de una sesión con el `random.Random` que recibe (`initial_wait`, `step_gap`, `reading_time`) | Dominio |
| `detect_risk` | Decide si una página muestra una señal de riesgo (`RiskSignal`) | Dominio |
| `sanitize_url` | Quita consulta y fragmento, conserva solo `/jobs/search/` y `/jobs/view/<id>` numérico y reduce el resto de rutas a su primer segmento, para que ningún alias llegue al log | Dominio |
| `build_search_urls` | Construye la URL de búsqueda de cada `Search`, sin repetidas | Dominio |
| `extract_cards` | Extrae las tarjetas mínimas de una página de resultados, sin depender de clases CSS | Dominio |
| `extract_offer_detail` | Extrae descripción, contacto, señales de confianza y tamaño de empresa del detalle (`OfferDetail`) | Dominio |
| `cap_limits` | Acota `Limits` a los topes duros de 3 búsquedas, 30 ofertas y 3 perfiles; un valor negativo vale 0 | Dominio |
| `OfferSource` | Puerto: `collect` devuelve las ofertas nuevas y el presupuesto final (`CollectionResult`) | Aplicación |
| `score_offer` / `select_daily_shortlist` | Calcula las seis subpuntuaciones y conserva hasta cinco por umbral y total | Dominio / aplicación |
| `build_daily_shortlist` | Recoge, filtra, puntúa y publica el resultado diario | Aplicación |
| `CompositeOfferSource` | Combina fuentes en orden y deduplica por identidad y URL | Aplicación |
| `ShortlistPublisher` | Puerto de salida para publicar las ofertas puntuadas | Aplicación |
| `RunBrake` | Frena la ejecución ante una señal y deja el bloqueo y el registro (`start`, `observe`, `finish`) | Aplicación |
| `LinkedInOfferSource` | Implementa `OfferSource` sobre `BrowserPage`: busca, abre el detalle y consulta el freno en cada página | Infraestructura (`browser`) |
| `InfoJobsOfferSource` / `AtsOfferSource` | Implementan `OfferSource` sobre APIs públicas oficiales | Infraestructura (`sources`) |
| `NotionShortlistPublisher` | Hace upsert del top 5 por fecha e identidad, sin descripción ni recruiter | Infraestructura (`notion`) |
| `find_criteria` | Lee `criteria.yaml`, lo valida y lo entrega como `Criteria` | Infraestructura (`storage`) |
| `pause` | Espera el número de segundos que recibe | Infraestructura (`browser`) |
| `connect` | Abre la sesión de Chrome con el perfil dedicado (`ChromeSession`) y comprueba que sigue iniciada | Infraestructura (`browser`) |
| `first_login` | Abre Chrome visible para que la persona inicie sesión a mano (`ChromeSession.first_login`; `composition.first_login` lo monta) | Infraestructura (`browser`) y composición |
| `close` | Cierra la sesión de Chrome y borra `data/chrome-port` | Infraestructura (`browser`) |

## Errores de dominio

- Cómo se entregan: excepciones.
- Catálogo: `src/job_helper/domain/errors.py`. Códigos: `rubric.weights_sum`, `run.risk_detected` y `run.blocked`, estos dos de tipo `CONFLICT` (`RiskDetectedError` y `RunBlockedError`).
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno.
- Qué se hace fuera del dominio: se muestra el mensaje sin secretos ni detalles internos.

### Errores técnicos de infraestructura

No son `DomainError` ni están en el catálogo. Llevan `reason` y, cuando la hay, la causa original en `__cause__` (`ChromeSessionError` no la tiene con `webdriver_detected` ni `session_missing`), y sus mensajes nunca incluyen valores del fichero, rutas del perfil ni cookies.

- `CriteriaFileError` (`storage/criteria_file.py`): lleva además `path` y `field`. `reason`: `file_not_found`, `file_unreadable`, `yaml_invalid`, `content_invalid`. Un `DomainError` al construir `Criteria` sube sin envolver.
- `ChromeSessionError` (`browser/chrome_session.py`). `reason`: `chrome_not_found`, `process_exited`, `port_unavailable`, `cdp_failed`, `webdriver_detected`, `session_missing`.
- `ExternalSourcesFileError`, `JsonHttpError`, `OfferSourceResponseError` y `NotionResponseError`: no incluyen cuerpos, URLs con consultas, credenciales ni contenido de ofertas.

## Verificación de fronteras

- Herramienta: import-linter, con los contratos en `pyproject.toml`.
- Comando: `uv run lint-imports`.
- Contratos: capas hacia el dominio; adaptadores independientes entre sí (`sources`, `ai`, `storage`, `browser` y `notion`); Playwright solo en `browser/`, PyYAML solo en `storage/` y LangChain/LangGraph solo en `ai/`.
- `tests/domain/test_imports.py` completa la regla de biblioteca estándar del dominio. `tests/test_boundaries.py` prueba los contratos de bibliotecas.
- `time.sleep` solo se llama en `infrastructure/browser/pause.py`.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-11-30 | R-AGT-07 | Playwright solo en `infrastructure/browser/` (antes, en `sources/`); LangChain y LangGraph solo en `infrastructure/ai/` | La sesión de Chrome vive en `browser/`; poder cambiar el origen de las ofertas o el modelo sin tocar el resto |
| 2026-11-30 | R-EST-06 | Las fronteras se comprueban en local | No hay integración continua |
| 2026-12-04 | R-DOM-01 | El dominio solo importa la biblioteca estándar; lo comprueba `tests/domain/test_imports.py` además de import-linter | import-linter no impide `pydantic` ni `yaml` en el dominio. El test recorre el AST, no detecta importaciones dinámicas y no prueba por sí solo que no haya E/S. Un test aparte comprueba que `human_pacer.py` no importa `time`; el azar entra por el constructor (R-PAR-01) |
| 2026-12-04 | R-AGT-07 | PyYAML solo en `infrastructure/storage/`; Pydantic valida allí la forma de `criteria.yaml` y sus modelos no salen del paquete | El formato del fichero no se filtra al dominio ni a la aplicación |
| 2026-12-04 | R-INF-01 | `find_criteria` se publica sin puerto de aplicación | El primer caso de uso que lo necesite define el puerto y `find_criteria` pasa a implementarlo |
| 2026-12-04 | R-DOM-01, R-INF-02 | Los modelos Pydantic comprueban la forma; las reglas de negocio las comprueba el dominio al construir `Criteria` | Los rangos y la suma de la rúbrica no se duplican en infraestructura |
| 2026-12-04 | R-AGT-03 | `RunBrake` es una clase con estado, no una función fábrica | Guarda las páginas y la fase de la ejecución entre `start`, `observe` y `finish` |
| 2026-12-04 | R-APL-03 | `RunBlockStore` y `RunLogStore` no tienen operación de borrado | Reanudar tras un bloqueo exige que la persona borre `data/run-block` a mano |
| 2026-12-04 | R-INF-01 | Las fuentes externas consumen APIs públicas mediante un puerto HTTP inyectable y Notion recibe solo el resumen puntuado | Poder probar sin red, sustituir proveedores y minimizar datos enviados |
