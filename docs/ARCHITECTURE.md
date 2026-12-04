# Arquitectura

Referencia para ubicar el código. Hoy las capas están vacías; lo marcado como previsto aún no existe.

## Mapa de capas

| Rol | Ruta | Notas |
| --- | --- | --- |
| Presentación | `notebooks/` | Prevista |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos (previstos) |
| Dominio | `src/job_helper/domain/` | Ofertas, filtros y deduplicación (previstos) |
| Infraestructura | `src/job_helper/infrastructure/` | `sources/` obtiene ofertas, `ai/` las puntúa, `storage/` guarda ficheros (previstos) |
| Shared | Sin carpeta | Se crea cuando haga falta |
| Platform | Sin carpeta | Se crea cuando haga falta |
| Raíz de composición | `src/job_helper/composition.py` | Único sitio que crea dependencias concretas |
| Plantillas locales | `profile.example.md` y `criteria.example.yaml`, en la raíz | Fuera de las capas. `profile.md` y `criteria.yaml` no se versionan |
| Pruebas | `tests/` | |

## Módulos

- Cómo se reconoce un módulo: hay uno solo, `job_helper`.
- API pública: los casos de uso que entrega `job_helper.composition`.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Solo invoca casos de uso y muestra el resultado |

## Intensidad y organización

- Intensidad:
  - `job_helper`: completa
- Organización: por capa
- Nombres de archivo: `snake_case.py`
- Unidades por archivo: un caso de uso o un puerto por archivo

## Estilo de los casos de uso

Clases que reciben sus puertos en el constructor y exponen `execute`.

## Errores de dominio

- Cómo se entregan: excepciones.
- Dónde vive el catálogo: `src/job_helper/domain/errors.py` (previsto).
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno.
- Qué se hace fuera del dominio: se muestra el mensaje sin secretos ni detalles internos.

## Verificación de fronteras

- Herramienta: import-linter, con los contratos en `pyproject.toml`.
- Comando: `uv run lint-imports`.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-11-30 | R-AGT-07 | Playwright solo en `infrastructure/sources/`; LangChain y LangGraph solo en `infrastructure/ai/` | Poder cambiar el origen de las ofertas o el modelo sin tocar el resto |
| 2026-11-30 | R-EST-06 | Las fronteras se comprueban en local | No hay integración continua |
