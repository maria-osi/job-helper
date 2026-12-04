# Arquitectura

Referencia para ubicar el código. El dominio ya tiene código; lo marcado como previsto aún no existe.

## Mapa de capas

| Rol | Ruta | Notas |
| --- | --- | --- |
| Presentación | `notebooks/` | Prevista |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos (previstos) |
| Dominio | `src/job_helper/domain/` | Oferta, criterios, filtro de exclusión, deduplicación, presupuesto de volumen y errores |
| Infraestructura | `src/job_helper/infrastructure/` | `sources/` obtiene ofertas, `ai/` las puntúa, `storage/` guarda ficheros (previstos) |
| Shared | Sin carpeta | Se crea cuando haga falta |
| Platform | Sin carpeta | Se crea cuando haga falta |
| Raíz de composición | `src/job_helper/composition.py` | Único sitio que crea dependencias concretas |
| Plantillas locales | `profile.example.md` y `criteria.example.yaml`, en la raíz | Fuera de las capas. `profile.md` y `criteria.yaml` no se versionan |
| Pruebas | `tests/` | La raíz tiene `test_skeleton.py`, `test_boundaries.py`, `test_gitignore.py` y `test_local_templates.py`. `tests/domain/` es el árbol paralelo del dominio. `tests/application/` y `tests/infrastructure/` están previstos |

## Módulos

- Cómo se reconoce un módulo: hay uno solo, `job_helper`.
- API pública: los casos de uso que entrega `job_helper.composition`.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Solo invoca casos de uso y muestra el resultado |

## Intensidad y organización

- Intensidad:
  - `job_helper`: completa. El dominio tiene reglas de negocio (el filtro de exclusión, la rúbrica y el presupuesto de volumen) y solo importa la biblioteca estándar
- Organización: por capa
- Nombres de archivo: `snake_case.py`
- Unidades por archivo: un caso de uso o un puerto por archivo. En el dominio, un archivo agrupa las unidades de un mismo concepto (por ejemplo `criteria.py`)

## Estilo de los casos de uso

Funciones fábrica que reciben sus puertos y devuelven `execute`. No se usan clases.

## Vocabulario de operaciones

Verbos del negocio con los que se nombran casos de uso, métodos, rutas y clientes de API. Antes de nombrar una operación, busca aquí su término; si no está, añádelo.

- Verbo de lectura: `find`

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

## Errores de dominio

- Cómo se entregan: excepciones.
- Dónde vive el catálogo: `src/job_helper/domain/errors.py`. Su único código por ahora es `rubric.weights_sum`.
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno.
- Qué se hace fuera del dominio: se muestra el mensaje sin secretos ni detalles internos.

## Verificación de fronteras

- Herramienta: import-linter, con los contratos en `pyproject.toml`.
- Comando: `uv run lint-imports`.
- `tests/domain/test_imports.py` completa la regla de biblioteca estándar del dominio, que import-linter no cubre.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-11-30 | R-AGT-07 | Playwright solo en `infrastructure/sources/`; LangChain y LangGraph solo en `infrastructure/ai/` | Poder cambiar el origen de las ofertas o el modelo sin tocar el resto |
| 2026-11-30 | R-EST-06 | Las fronteras se comprueban en local | No hay integración continua |
| 2026-12-04 | R-DOM-01 | El dominio solo importa la biblioteca estándar, y lo comprueba `tests/domain/test_imports.py` además de import-linter | import-linter no impide `pydantic` ni `yaml` en el dominio. El test recorre el AST y no detecta importaciones dinámicas (`importlib`, `__import__`). Admite cualquier módulo de la biblioteca estándar, incluidos los de entrada y salida, y ningún test afirma que el dominio no hace E/S |
