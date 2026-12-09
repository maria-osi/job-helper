# Arquitectura

Referencia para ubicar el código. Todo existe, aunque `infrastructure/sources/` es un paquete sin código.

## Mapa de capas

| Rol | Ruta | Notas |
| --- | --- | --- |
| Presentación | `notebooks/` | `daily_shortlist.ipynb` y `offer_chat.ipynb`; solo importan `job_helper.bootstrap` |
| Aplicación | `src/job_helper/application/` | Casos de uso `build_daily_shortlist`, `build_purge_old_offers` y `build_find_offers`; `RunBrake`; puertos de bloqueo, log, sesión y página de navegador, `OfferSource`, `CriteriaSource`, `ProfileSource`, `OfferStateStore`, `SemanticMemory`, `OfferCatalog`, `TechnologyExtractor`, `QuestionInterpreter` y `AnswerWriter`; `OfferChatModelError` y `TechnologyExtractionError` |
| Dominio | `src/job_helper/domain/` | Oferta, criterios (con `must_mention`), exclusión, puntuación, estado de oferta, oferta catalogada (con el juicio de cobertura de sus habilidades, `SkillCoverage`, con su indicador `required`, y `Coverage` en `skill_coverage.py`), consulta del chat (`OfferQuery`), búsqueda y resumen de ofertas, plazos de conservación, deduplicación, presupuesto de volumen, ritmo humano, señales de riesgo, URLs, extracción de HTML y errores. Solo biblioteca estándar |
| Infraestructura | `src/job_helper/infrastructure/` | `browser/` (sesión de Chrome por CDP, espera real y `LinkedInOfferSource`), `storage/` (`criteria.yaml`, `profile.md`, bloqueo y log en `data/`, y el catálogo de ofertas `data/offer-catalog.sqlite` con `sqlite3`), `ai/` (estado de ofertas en SQLite, memoria con Mem0, Qdrant y embeddings de Ollama, `GroqClient`, `AiTechnologyExtractor` y los adaptadores del chat con Groq). `sources/` existe como paquete sin código |
| Shared y Platform | Sin carpeta | Se crean cuando haga falta |
| Raíz de composición | `src/job_helper/bootstrap/` | Único sitio que crea dependencias concretas y el único que importa `ai`, `storage` y `browser` a la vez. Con `bootstrap/project_root.py` (`find_project_root`, `ProjectRootError`) localiza la raíz del proyecto, y `list_daily_shortlist` ejecuta la sesión y la lista en un hilo propio sin bucle `asyncio`. Expone `list_daily_shortlist`, `build_daily_shortlist_service`, `build_purge_old_offers_service`, `build_find_offers_service`, `find_offers` y `first_login` |
| Plantillas locales | `profile.example.md` y `criteria.example.yaml`, en la raíz | Fuera de las capas. `profile.md` y `criteria.yaml` no se versionan |
| Pruebas | `tests/` | Árboles paralelos a `src/` (`domain/`, `application/`, `infrastructure/`) y, en la raíz, los tests de fronteras, de `.gitignore` y de plantillas |

## Módulos

- Cómo se reconoce un módulo: hay uno solo, `job_helper`.
- API pública: los casos de uso que entrega `job_helper.bootstrap`.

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

- Verbos: `find` (leer), `pause` (esperar; solo en infraestructura), `complete` (pedir una respuesta al modelo; solo en infraestructura), `detect` (reconocer una señal), `observe` (registrar una página vista), `connect` (abrir una sesión), `build` (construir un valor o montar un caso de uso), `extract` (sacar datos del HTML, las habilidades que exige una oferta o el texto del stack del perfil), `cap` (acotar a un tope), `collect` (recoger ofertas de una fuente), `score` (puntuar una oferta), `mark` (fijar el estado de una oferta), `purge` (suprimir lo que pasó su plazo), `interpret` (convertir una pregunta en una consulta), `select` (elegir las ofertas que cumplen una consulta), `summarize` (calcular los hechos de un conjunto de ofertas), `write` (redactar texto sobre ofertas ya elegidas), `type` (escribir en el cuadro de búsqueda), `clear` (vaciar el cuadro de búsqueda), `submit` (enviar la búsqueda), `save` (guardar una oferta en el catálogo) y `list` (leer todo el catálogo).

Todas son del módulo `job_helper`.

| Operación | Qué significa en el negocio | Capa |
| --- | --- | --- |
| `exclude_offer` | Decide si una oferta se descarta y con qué regla de los criterios; es el segundo filtro, con la descripción y el detalle. La regla `must_mention` descarta si la lista no está vacía, hay descripción y ni título ni descripción contienen un término como palabra completa | Dominio |
| `exclude_card` | Primer filtro, con los datos de la tarjeta: solo `title_words` sobre el título y `companies` sobre la empresa | Dominio |
| `deduplicate_offers` | Quita del lote las ofertas con un ID de LinkedIn ya visto o repetido | Dominio |
| `volume_budget` | Presupuesto de volumen: cuenta búsquedas, ofertas abiertas y perfiles visitados (`record_*`) y señala el máximo (`*_limit_reached`) | Dominio |
| `HumanPacer` | Calcula las esperas de una sesión con el `random.Random` que recibe (`initial_wait`, `step_gap`, `reading_time` y `keystroke_gap`, la pausa entre carácter y carácter al teclear) | Dominio |
| `detect_risk` | Decide si una página muestra una señal de riesgo (`RiskSignal`) | Dominio |
| `sanitize_url` | Quita consulta y fragmento, conserva solo `/jobs/search/` y `/jobs/view/<id>` numérico y reduce el resto de rutas a su primer segmento, para que ningún alias llegue al log | Dominio |
| `build_search_urls` | Construye la URL de búsqueda de cada `Search`, con `keywords`, sin repetidas; ningún código de producción la usa ya | Dominio |
| `build_search_targets` | Construye el destino (`SearchTarget`) de cada `Search`, sin repetidos: la URL sin `keywords` y la frase en español que se escribe, con roles, ubicaciones, modalidades y antigüedad, sin ` OR `; vacía si ningún criterio aporta texto | Dominio |
| `extract_cards` | Extrae las tarjetas mínimas de una página de resultados, sin depender de clases CSS: una por ID de `componentkey` `job-card-component-ref-<id>`, con la modalidad si la ubicación la dice; sin esos elementos, una por enlace `/jobs/view/<id>` | Dominio |
| `find_modality` | Reconoce la modalidad de un texto con la tabla `MODALITY_TEXTS`, que usan también la frase de búsqueda, la tarjeta y el detalle | Dominio |
| `extract_offer_detail` | Extrae descripción, contacto, modalidad, ubicación, señales de confianza y tamaño de empresa del detalle (`OfferDetail`), con encabezados en español e inglés. Cada sección acaba en el siguiente encabezado o en la primera línea visible dentro de `footer`, `nav` o `aside`. Modalidad y ubicación salen solo de etiquetas y texto visible; la ubicación es la línea anterior al primer separador previo a las solicitudes (`None` si el separador va antes de cualquier texto) o, sin separador, la última línea con letra o cifra. Sin coincidencia quedan `None`. «N empleados» y «N+ empleados» dan tamaño `(N, N)` y señal `employee_count`. Equipo de contratación y las señales `verified_page`, `company_age`, `recruitment_agency_or_consultancy` y `repost` solo se leen si la página las muestra, sin verificar con una página que las traiga | Dominio |
| `extract_stack_text` | Extrae el texto de las secciones «Dominado» y «En aprendizaje» del perfil, y nada más, para enviarlo al extractor | Dominio |
| `find_project_root` | Sube desde una ruta hasta el primer directorio con `pyproject.toml`; sin él, lanza `ProjectRootError` | Composición (`bootstrap`) |
| `cap_limits` | Acota `Limits` a los topes duros de 3 búsquedas, 30 ofertas y 3 perfiles; un valor negativo vale 0 | Dominio |
| `build_daily_shortlist` | Caso de uso: recoge, obtiene el texto del stack del perfil con `extract_stack_text`, pide el juicio de cobertura de todas las ofertas nuevas, las puntúa y devuelve hasta cinco; guarda el perfil y cada oferta puntuada con su juicio en la memoria y en el catálogo y las marca `visto`. Si la extracción falla, no guarda ni marca nada | Aplicación |
| `TechnologyExtractor` | Puerto: `extract(title, description, stack)` devuelve una tupla de `SkillCoverage` con las habilidades que exige la oferta y su cobertura por el stack; recibe título, descripción y el texto de «Dominado» y «En aprendizaje», nada más del perfil. Lanza `TechnologyExtractionError` | Aplicación |
| `score_offer` | Puntúa una oferta de 0 a 100 con la rúbrica; recibe los `SkillCoverage` ya juzgados y no hace entrada ni salida. `stack_fit` es el porcentaje ponderado de las habilidades (`MASTERED_WEIGHT` por `FULL`, `LEARNING_WEIGHT` por `PARTIAL`, 0 por `NONE`); una habilidad valorable (`required=False`) sin cubrir no cuenta ni en numerador ni en denominador, y cubierta pesa como un requisito; sin habilidades, o con solo valorables `NONE`, vale 50. La puntuación es determinista a partir del juicio guardado | Dominio |
| `build_purge_old_offers` | Caso de uso de borrado manual: suprime de la memoria y del catálogo las ofertas con más de 30 días y 5 años de bloqueo y devuelve cuántas se suprimieron de la memoria | Aplicación |
| `build_find_offers` | Caso de uso del chat: interpreta la pregunta, elige en el catálogo hasta cinco ofertas, calcula el resumen y pide al modelo las frases y el texto del resumen. No abre LinkedIn ni escribe estado ni memoria | Aplicación |
| `build_offer_query` | Valida la salida del modelo y construye `OfferQuery` (periodo y términos) o lanza `query.invalid` | Dominio |
| `check_question` | Recorta la pregunta y rechaza la vacía (`question.empty`) o la de más de 500 caracteres (`question.too_long`) | Dominio |
| `select_offers` | Filtra el catálogo por periodo, plazo de conservación y términos como palabra completa; ordena por total, fecha de visto e ID; devuelve las coincidencias | Dominio |
| `summarize_offers` | Calcula los hechos del conjunto de coincidencias: número, empresas, modalidades y rango salarial (`OfferSummary`) | Dominio |
| `suppression_cutoff` | Fecha anterior a la cual una oferta se suprime (30 días más 5 años de bloqueo) | Dominio |
| `CatalogedOffer` | Oferta puntuada con modalidad, salario, descripción, subpuntuaciones, total y fecha de visto; sin `hiring_contact` | Dominio |
| `OfferCatalog` | Puerto del catálogo: `save`, `list_offers`, `suppress_before` | Aplicación |
| `QuestionInterpreter` | Puerto: `interpret` devuelve la salida del modelo sin validar; el dominio la valida | Aplicación |
| `AnswerWriter` | Puerto: `write` devuelve el borrador (`DraftAnswer`) con el texto del resumen y una frase por ID | Aplicación |
| `OfferStateStore` | Puerto del estado de cada oferta: `load_known_ids`, `mark_state`, `mark_rejected`, `mark_applied` | Aplicación |
| `SemanticMemory` | Puerto de la memoria: guarda el perfil y cada oferta puntuada, haya o no entrado en la lista | Aplicación |
| `SqliteOfferCatalog` | Implementa `OfferCatalog` con `sqlite3` en `data/offer-catalog.sqlite`; guarda el juicio (`skill`, `coverage`, `required`) en la columna `skill_coverage` (JSON; las filas sin `required` se leen como requisito, y uno no booleano es fila corrupta) y los nombres en `technologies`; añade `skill_coverage` a un catálogo anterior al guardar, con lista vacía en sus filas | Infraestructura (`storage`) |
| `AiTechnologyExtractor` | Implementa `TechnologyExtractor` sobre `GroqClient`. Envía título, descripción y stack, y pide objetos `{skill, coverage, required}`; `required` es `false` para lo que la oferta marca como «se valorará» o «deseable», vale `true` si falta y un valor no booleano invalida la respuesta. Normaliza la lista: recorta, quita vacías y repetidas sin mayúsculas ni tildes y topa a 30; un valor de cobertura desconocido invalida la respuesta | Infraestructura (`ai`) |
| `GroqClient` | `complete` pide una respuesta de chat a Groq con `urllib`, en una URL fija, con `AI_API_KEY` y `AI_CHAT_MODEL`, tiempo máximo de espera, sin seguir redirecciones y con reintento acotado solo ante 429 (`retry-after`). Recibe la función de espera | Infraestructura (`ai`) |
| `GroqQuestionInterpreter`, `GroqAnswerWriter` | Implementan `QuestionInterpreter` y `AnswerWriter` sobre `GroqClient`; piden un objeto JSON | Infraestructura (`ai`) |
| `AiSettings` | Clave y modelo de Groq leídos de `AI_API_KEY` y `AI_CHAT_MODEL`, sin valor por defecto, y las URL locales de Qdrant y Ollama, que deben ser de loopback | Infraestructura (`ai`) |
| `SqliteOfferStateStore` | Implementa `OfferStateStore` sobre `SqliteStore` de LangGraph | Infraestructura (`ai`) |
| `Mem0SemanticMemory` | Implementa `SemanticMemory` y el borrado con Mem0 y Qdrant, sin inferencia, con embeddings de Ollama (`qwen3-embedding:0.6b`, 1024 dimensiones) en la colección `job_helper_qwen3`. La colección anterior `job_helper`, si existe, solo se lee y se borra | Infraestructura (`ai`) |
| `build_daily_shortlist_service`, `build_purge_old_offers_service`, `build_find_offers_service` | Montan los casos de uso con sus adaptadores | Composición |
| `find_offers` | Entrada del notebook del chat: valida la configuración de Groq, ejecuta el caso de uso y convierte todo fallo en `FindOffersError` | Composición |
| `OfferSource` | Puerto: `collect` devuelve las ofertas nuevas y el presupuesto final (`CollectionResult`) | Aplicación |
| `RunBrake` | Frena la ejecución ante una señal y deja el bloqueo y el registro (`start`, `observe`, `finish`) | Aplicación |
| `BrowserPage` | Puerto de la página: navegar, desplazar, leer y buscar (`clear_search`, `type_character`, `submit_search`). Solo vacía y escribe en el cuadro de búsqueda | Aplicación |
| `LinkedInOfferSource` | Implementa `OfferSource` sobre `BrowserPage`: si el destino trae frase, vacía el cuadro, la teclea con las pausas de `keystroke_gap` y la envía, descarta tarjetas con `exclude_card`, abre el detalle con el mismo scroll por pasos que la búsqueda, aplica `exclude_offer` y consulta el freno en cada página | Infraestructura (`browser`) |
| `find_criteria` | Lee `criteria.yaml`, lo valida y lo entrega como `Criteria`; `must_mention` es una clave obligatoria de primer nivel (lista de textos) | Infraestructura (`storage`) |
| `pause` | Espera el número de segundos que recibe | Infraestructura (`browser`) |
| `connect` | Abre la sesión de Chrome con el perfil dedicado (`ChromeSession`, que recibe `profile_dir` y `data_dir` sin rutas por defecto) y comprueba que sigue iniciada | Infraestructura (`browser`) |
| `first_login` | Abre Chrome visible para que la persona inicie sesión a mano (`ChromeSession.first_login`; `bootstrap.first_login` lo monta) | Infraestructura (`browser`) y composición |
| `close` | Cierra la sesión de Chrome y borra `data/chrome-port` | Infraestructura (`browser`) |

## Errores de dominio

- Cómo se entregan: excepciones.
- Catálogo: `src/job_helper/domain/errors.py`. Códigos: `rubric.weights_sum`, `query.invalid`, `question.empty` y `question.too_long`, de tipo `VALIDATION`, y `run.risk_detected` y `run.blocked`, de tipo `CONFLICT` (`RiskDetectedError` y `RunBlockedError`).
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno.
- Qué se hace fuera del dominio: se muestra el mensaje sin secretos ni detalles internos.

### Errores técnicos de infraestructura

No son `DomainError` ni están en el catálogo. Sus mensajes no incluyen claves, cookies ni el contenido de ficheros, ofertas, preguntas o respuestas. Los atributos y la causa encadenada dependen de cada error.

- `CriteriaFileError` (`storage/criteria_file.py`): lleva además `path` y `field`. `reason`: `file_not_found`, `file_unreadable`, `yaml_invalid`, `content_invalid`. Su mensaje nombra la ruta del fichero. La causa original va en `__cause__`, salvo cuando el contenido no es un mapa de claves, que no tiene causa. Un `DomainError` al construir `Criteria` sube sin envolver.
- `ProfileFileError` (`storage/profile_file.py`): lleva además `path`. `reason`: `file_not_found`, `file_unreadable`. Su mensaje nombra la ruta del perfil y la causa original va en `__cause__`.
- `AiConfigError` (`ai/settings.py`): lleva `field`, sin `reason`. Su mensaje nombra la variable o el campo sin escribir el valor. Se lanza al validar los ajustes, sin causa.
- `SemanticMemoryError` (puerto en `application/semantic_memory.py`): mensaje fijo, sin `reason`. Se relanza sin la causa encadenada (`from None`) para que ninguna traza muestre la clave ni los textos.
- `ChromeSessionError` (`browser/chrome_session.py`). `reason`: `chrome_not_found`, `process_exited`, `port_unavailable`, `cdp_failed`, `event_loop`, `webdriver_detected`, `session_missing`, `search_failed`. La causa va en `__cause__`, salvo con `event_loop`, `webdriver_detected`, `session_missing` y `search_failed`. `search_failed` lo lanza el adaptador de página de `cdp_connector.py` ante cualquier fallo de `clear_search`, `type_character` o `submit_search`, con mensaje fijo y sin la causa encadenada (`from None`). `event_loop` lo lanza `PlaywrightCdpConnector.connect` si hay un bucle `asyncio` en marcha en su hilo; `ChromeSession` no lo reintenta y, al fallar `connect`, deja Chrome terminado y `data/chrome-port` borrado.
- `ProjectRootError` (`bootstrap/project_root.py`): no se halló `pyproject.toml` hacia arriba; mensaje fijo, sin `reason`.
- `GroqRequestError` (`ai/groq_client.py`), `OfferChatModelError` (puerto, `application/offer_chat_model_error.py`), `OfferCatalogError` (puerto, `application/offer_catalog.py`) y `TechnologyExtractionError` (puerto, `application/technology_extractor.py`): no llevan `reason`, dan un mensaje fijo, nunca la clave, la URL, la pregunta, el perfil, las ofertas, la respuesta ni las rutas, y no encadenan la causa (`from None` al traducir un fallo). `GroqClient` lanza `GroqRequestError` si la petición falla o la respuesta HTTP no trae el texto. Los adaptadores del chat lo traducen a `OfferChatModelError`, que dan también cuando el texto del modelo no es un objeto JSON. Un objeto JSON con otra forma no da ese error: el dominio rechaza la consulta con `query.invalid` y `GroqAnswerWriter` descarta los textos que no valen. `AiTechnologyExtractor` traduce `GroqRequestError` y una respuesta que no es el array esperado a `TechnologyExtractionError`.
- `DailyShortlistError` y `FindOffersError` son errores de la capa de composición (`bootstrap`): no son un `DomainError` y no pertenecen al catálogo de errores del dominio. `FindOffersError` lleva un mensaje seguro y los fallos desconocidos dan un texto genérico. `DailyShortlistError` lleva también el mensaje de `TechnologyExtractionError`.

## Verificación de fronteras

- Herramienta: import-linter, con los contratos en `pyproject.toml`.
- Comando: `uv run lint-imports`.
- Contratos: capas hacia el dominio; adaptadores independientes entre sí (`sources`, `ai`, `storage` y `browser`); un contrato `forbidden` por biblioteca externa: Playwright solo en `browser/`, PyYAML solo en `storage/`, y LangChain, LangGraph, Mem0 y Qdrant solo en `ai/`. Pydantic no tiene contrato: se usa solo en `storage/`.
- `tests/domain/test_imports.py` completa la regla de biblioteca estándar del dominio. `tests/test_boundaries.py` prueba los contratos de bibliotecas.
- `time.sleep` solo se llama en `infrastructure/browser/pause.py`. Como los adaptadores no se importan entre sí, `bootstrap` inyecta `pause` en `GroqClient`.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-11-30 | R-AGT-07 | Playwright solo en `infrastructure/browser/` (antes, en `sources/`); LangChain y LangGraph solo en `infrastructure/ai/` | La sesión de Chrome vive en `browser/`; poder cambiar el origen de las ofertas o el modelo sin tocar el resto |
| 2026-11-30 | R-EST-06 | Las fronteras se comprueban en local | No hay integración continua |
| 2026-12-04 | R-DOM-01 | El dominio solo importa la biblioteca estándar; lo comprueba `tests/domain/test_imports.py` además de import-linter | import-linter no impide `pydantic` ni `yaml` en el dominio. El test recorre el AST, no detecta importaciones dinámicas y no prueba por sí solo que no haya E/S. Un test aparte comprueba que `human_pacer.py` no importa `time`; el azar entra por el constructor (R-PAR-01) |
| 2026-12-04 | R-AGT-07 | PyYAML solo en `infrastructure/storage/`; Pydantic valida allí la forma de `criteria.yaml` y sus modelos no salen del paquete | El formato del fichero no se filtra al dominio ni a la aplicación |
| 2026-12-04 | R-INF-01 | `find_criteria` convive con `FileCriteriaSource`, que implementa el puerto `CriteriaSource` | El caso de uso de la lista diaria definió el puerto; `find_criteria` sigue como función de lectura |
| 2026-12-04 | R-DOM-01, R-INF-02 | Los modelos Pydantic comprueban la forma; las reglas de negocio las comprueba el dominio al construir `Criteria` | Los rangos y la suma de la rúbrica no se duplican en infraestructura |
| 2026-12-04 | R-AGT-03 | `RunBrake` es una clase con estado, no una función fábrica | Guarda las páginas y la fase de la ejecución entre `start`, `observe` y `finish` |
| 2026-12-04 | R-APL-03 | `RunBlockStore` y `RunLogStore` no tienen operación de borrado | Reanudar tras un bloqueo exige que la persona borre `data/run-block` a mano |
| 2026-12-04 | R-FLU-08 | La raíz de composición es el paquete `bootstrap/`, que recibe la página, las rutas y los ajustes y no lee `.env` ni el entorno | Un montaje por caso de uso; quien llama abre y cierra Chrome |
| 2026-12-04 | R-INF-01 | El estado de ofertas (SQLite de LangGraph) y la memoria (Mem0 y Qdrant) viven en `infrastructure/ai/` | Mantiene LangChain, LangGraph, Mem0 y Qdrant en un solo paquete |
| 2026-12-04 | R-APL-03 | El caso de uso solo conoce los puertos `OfferStateStore` y `SemanticMemory`; los plazos de conservación son constantes del dominio | Los plazos no son configurables y no dependen de ningún adaptador |
| 2026-12-04 | R-INF-01, R-AGT-07 | (Sustituida el 2026-12-06 en proveedor, SDK, contrato y dependencia) Claude va detrás de los puertos `QuestionInterpreter` y `AnswerWriter`; el SDK `anthropic` solo se importa en `infrastructure/ai/anthropic_client.py` y lo limita el contrato «Anthropic solo en ai». Dependencia nueva: `anthropic>=2.17.0` | Poder cambiar de modelo sin tocar la aplicación; el SDK oficial evita reimplementar autenticación y errores de la API |
| 2026-12-04 | R-INF-02 | El catálogo de ofertas vive en `infrastructure/storage/` con `sqlite3`, separado del estado (`ai/`, LangGraph) y de la memoria (Mem0) | Es un almacén propio con su puerto `OfferCatalog`; el chat solo lo lee |
| 2026-12-04 | R-DOM-01, R-PAR-01 | La búsqueda y el resumen (`select_offers`, `summarize_offers`) son código determinista del dominio; el modelo solo interpreta la pregunta y redacta texto, y la fecha de hoy entra por parámetro | El modelo no decide qué ofertas salen ni calcula los hechos |
| 2026-12-04 | R-FLU-08 | (Sustituida el 2026-12-06) `AnthropicClient` acepta un cliente del SDK inyectable y fija la URL oficial de la API, el tiempo máximo de espera y un reintento; no hereda `ANTHROPIC_BASE_URL` | Probar sin red y no enviar datos a otro destino por una variable de entorno |
| 2026-12-05 | R-INF-01, R-DOM-01, R-PAR-01 | El juicio de cobertura va detrás del puerto `TechnologyExtractor`; `score_offer` recibe los `SkillCoverage` ya juzgados y no hace entrada ni salida. Se extrae todo el lote antes de guardar | La puntuación sigue siendo determinista a partir del juicio guardado y un fallo de la API no deja memoria, catálogo ni estado a medias |
| 2026-12-06 | R-ERR-03 | `search_failed` no conserva la causa (`from None`) | El error de Playwright puede copiar el HTML del campo y la URL con las palabras buscadas |
| 2026-12-06 | R-INF-01, R-AGT-07 | El chat y la extracción usan Groq por su API compatible con OpenAI, detrás de los mismos puertos, con `urllib` y sin SDK. Se retiran el SDK `anthropic` y su contrato | Cambio de proveedor del modelo sin tocar dominio ni aplicación y sin dependencias nuevas |
| 2026-12-06 | R-FLU-08 | `GroqClient` fija la URL de la API en el código y recibe la espera y la función de envío | No enviar datos a otro destino por una variable de entorno y probar sin red ni esperas |
| 2026-12-06 | R-INF-01 | Los embeddings salen de Ollama local por el proveedor `openai` de Mem0, en una colección nueva; la anterior se mantiene solo para borrar | El perfil y las ofertas no salen del ordenador para los embeddings; el proveedor `ollama` de Mem0 exige otro paquete y descarga el modelo si falta |
