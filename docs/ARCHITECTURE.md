# Arquitectura

Referencia para ubicar el código. El dominio, el lector de `criteria.yaml` y el ritmo humano ya tienen código; lo marcado como previsto aún no existe.

## Mapa de capas

| Rol | Ruta | Notas |
| --- | --- | --- |
| Presentación | `notebooks/` | Prevista |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos (previstos) |
| Dominio | `src/job_helper/domain/` | Oferta, criterios, filtro de exclusión, deduplicación, presupuesto de volumen, errores y ritmo humano (`human_pacer.py`: `HumanPacer` calcula las duraciones con el `random.Random` que recibe y no espera) |
| Infraestructura | `src/job_helper/infrastructure/` | `sources/` obtiene ofertas y `ai/` las puntúa (previstos). `browser/` hace la espera real (`pause.py`: `pause(seconds)` llama a `time.sleep`; no calcula duraciones). `storage/` lee `criteria.yaml` (`criteria_file.py`) y contiene los modelos Pydantic que validan su forma (`criteria_schema.py`, privado del paquete) |
| Shared | Sin carpeta | Se crea cuando haga falta |
| Platform | Sin carpeta | Se crea cuando haga falta |
| Raíz de composición | `src/job_helper/composition.py` | Único sitio que crea dependencias concretas |
| Plantillas locales | `profile.example.md` y `criteria.example.yaml`, en la raíz | Fuera de las capas. `profile.md` y `criteria.yaml` no se versionan |
| Pruebas | `tests/` | La raíz tiene `test_skeleton.py`, `test_boundaries.py`, `test_gitignore.py` y `test_local_templates.py`. `tests/domain/` y `tests/infrastructure/` son los árboles paralelos del dominio y la infraestructura (`tests/infrastructure/storage/test_criteria_file.py`). El ritmo humano se prueba en `tests/domain/test_human_pacer.py` y `tests/infrastructure/test_pause.py`, y `tests/test_boundaries.py` cubre `browser`. `tests/application/` está previsto |

## Módulos

- Cómo se reconoce un módulo: hay uno solo, `job_helper`.
- API pública: los casos de uso que entrega `job_helper.composition`.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Solo invoca casos de uso y muestra el resultado |

## Intensidad y organización

- Intensidad:
  - `job_helper`: completa. El dominio tiene reglas de negocio (el filtro de exclusión, la rúbrica, el presupuesto de volumen y el cálculo del ritmo humano) y solo importa la biblioteca estándar
- Organización: por capa
- Nombres de archivo: `snake_case.py`
- Unidades por archivo: un caso de uso o un puerto por archivo. En el dominio, un archivo agrupa las unidades de un mismo concepto (por ejemplo `criteria.py`)

## Estilo de los casos de uso

Funciones fábrica que reciben sus puertos y devuelven `execute`. No se usan clases.

## Vocabulario de operaciones

Verbos del negocio con los que se nombran casos de uso, métodos, rutas y clientes de API. Antes de nombrar una operación, busca aquí su término; si no está, añádelo.

- Verbo de lectura: `find`
- Verbo de espera: `pause` (solo en infraestructura; el dominio calcula las duraciones con `HumanPacer`)

| Módulo | Operación | Qué significa en el negocio | Caso de uso y ruta |
| --- | --- | --- | --- |
| `job_helper` | `exclude_offer` | Decide si una oferta se descarta y con qué regla de los criterios | Sin caso de uso todavía. `src/job_helper/domain/exclusion.py` |
| `job_helper` | `deduplicate_offers` | Quita del lote las ofertas con un ID de LinkedIn ya visto o repetido | Sin caso de uso todavía. `src/job_helper/domain/deduplication.py` |
| `job_helper` | `volume_budget` | Crea el presupuesto de volumen con los límites de los criterios y las cuentas a cero | Sin caso de uso todavía. `src/job_helper/domain/volume_budget.py` |
| `job_helper` | `record_search` | Cuenta una búsqueda en el presupuesto | Sin caso de uso todavía. `src/job_helper/domain/volume_budget.py` |
| `job_helper` | `record_offer_opened` | Cuenta una oferta abierta en el presupuesto | Sin caso de uso todavía. `src/job_helper/domain/volume_budget.py` |
| `job_helper` | `record_profile_visited` | Cuenta un perfil visitado en el presupuesto | Sin caso de uso todavía. `src/job_helper/domain/volume_budget.py` |
| `job_helper` | `search_limit_reached` | Señala que las búsquedas llegaron al máximo | Sin caso de uso todavía. `src/job_helper/domain/volume_budget.py` |
| `job_helper` | `offer_limit_reached` | Señala que las ofertas abiertas llegaron al máximo | Sin caso de uso todavía. `src/job_helper/domain/volume_budget.py` |
| `job_helper` | `profile_limit_reached` | Señala que los perfiles visitados llegaron al máximo | Sin caso de uso todavía. `src/job_helper/domain/volume_budget.py` |
| `job_helper` | `HumanPacer` | Calcula las esperas de una sesión con el `random.Random` que recibe | Sin caso de uso todavía. `src/job_helper/domain/human_pacer.py` |
| `job_helper` | `initial_wait` | Calcula la espera al inicio de la ejecución, uniforme en 2-9 s | Sin caso de uso todavía. `src/job_helper/domain/human_pacer.py` |
| `job_helper` | `step_gap` | Calcula el hueco entre pasos: con probabilidad 0,08 uno largo (10-30 s) y, si no, uno corto (0,6-2,4 s) | Sin caso de uso todavía. `src/job_helper/domain/human_pacer.py` |
| `job_helper` | `reading_time` | Calcula el tiempo de lectura de un texto: crece con su longitud, con un piso de 0,4 s y un tope de 20 s | Sin caso de uso todavía. `src/job_helper/domain/human_pacer.py` |
| `job_helper` | `pause` | Espera el número de segundos que recibe | Sin caso de uso todavía. `src/job_helper/infrastructure/browser/pause.py` |
| `job_helper` | `find_criteria` | Lee `criteria.yaml`, lo valida y lo entrega como `Criteria` | Sin caso de uso todavía. `src/job_helper/infrastructure/storage/criteria_file.py` |

## Errores de dominio

- Cómo se entregan: excepciones.
- Dónde vive el catálogo: `src/job_helper/domain/errors.py`. Su único código por ahora es `rubric.weights_sum`.
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno.
- Qué se hace fuera del dominio: se muestra el mensaje sin secretos ni detalles internos.

### Error técnico del cargador de criterios

`CriteriaFileError` (`src/job_helper/infrastructure/storage/criteria_file.py`) es el error técnico de `find_criteria`; no es un `DomainError` y no está en el catálogo. Lleva `path`, `field` (con índices de lista, como `searches[0].modality`, o vacío si no hay campo), `reason` y la causa original en `__cause__`.

| `reason` | Cuándo |
| --- | --- |
| `file_not_found` | El fichero no existe |
| `file_unreadable` | Es un directorio, no hay permiso o no está en UTF-8 |
| `yaml_invalid` | La sintaxis no es válida o hay una etiqueta que `yaml.safe_load` rechaza |
| `content_invalid` | La raíz no es un mapa, falta una clave, sobra una clave, un tipo es incorrecto o una modalidad no es válida |

El mensaje nombra la ruta y los campos, y nunca los valores del fichero, que son datos personales. Un `DomainError` que lance el dominio al construir `Criteria` (como `rubric.weights_sum`) sube sin envolver y con su código.

## Verificación de fronteras

- Herramienta: import-linter, con los contratos en `pyproject.toml`.
- Comando: `uv run lint-imports`.
- Contratos: capas hacia el dominio, adaptadores independientes entre sí (`sources`, `ai`, `storage` y `browser`), y un contrato `forbidden` por biblioteca externa: Playwright solo en `sources/`, PyYAML (`yaml`) solo en `storage/` y LangChain y LangGraph solo en `ai/`. Pydantic no tiene contrato propio: se usa solo en `storage/` y `tests/domain/test_imports.py` comprueba que el dominio no lo importa.
- `tests/domain/test_imports.py` completa la regla de biblioteca estándar del dominio, que import-linter no cubre.
- `browser` no usa bibliotecas externas y no tiene contrato `forbidden`. `time.sleep` solo se llama en `infrastructure/browser/pause.py`; `human_pacer.py` no importa `time`.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-11-30 | R-AGT-07 | Playwright solo en `infrastructure/sources/`; LangChain y LangGraph solo en `infrastructure/ai/` | Poder cambiar el origen de las ofertas o el modelo sin tocar el resto |
| 2026-11-30 | R-EST-06 | Las fronteras se comprueban en local | No hay integración continua |
| 2026-12-04 | R-DOM-01 | El dominio solo importa la biblioteca estándar, y lo comprueba `tests/domain/test_imports.py` además de import-linter | import-linter no impide `pydantic` ni `yaml` en el dominio. El test recorre el AST y no detecta importaciones dinámicas (`importlib`, `__import__`). Admite cualquier módulo de la biblioteca estándar, incluidos los de entrada y salida, así que no comprueba por sí solo que el dominio no hace E/S. Para el ritmo humano, un test aparte comprueba que `human_pacer.py` no importa `time` ni contiene la cadena `sleep`. El azar entra por el constructor de `HumanPacer`, según R-PAR-01 |
| 2026-12-04 | R-AGT-07 | PyYAML solo en `infrastructure/storage/`, con un contrato de import-linter; Pydantic valida allí la forma de `criteria.yaml` y sus modelos no salen del paquete | Misma motivación que Playwright: el formato del fichero no se filtra al dominio ni a la aplicación. PyYAML pasó a dependencia de ejecución |
| 2026-12-04 | R-INF-01 | `find_criteria` se publica sin puerto de aplicación | Los casos de uso quedan fuera de esta tarea. El primer caso de uso que lo necesite define el puerto y `find_criteria` pasa a implementarlo |
| 2026-12-04 | R-DOM-01, R-INF-02 | Los modelos Pydantic comprueban la forma (claves, tipos, valores de `Modality`); las reglas de negocio las comprueba el dominio al construir `Criteria` | El rango de los límites, la relación entre salario mínimo y deseado y la suma de la rúbrica no se duplican en infraestructura |
