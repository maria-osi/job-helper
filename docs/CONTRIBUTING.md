# Cómo contribuir a job-helper

## Contexto

`job-helper` es una ayuda personal para buscar empleo: prepara una lista diaria de ofertas, consulta el catálogo local y genera documentos de candidatura. Antes de proponer un cambio, lee [`AGENTS.md`](../AGENTS.md), la [constitución del proyecto](CONSTITUTION.md) y el [README](../README.md).

## Reglas que no se rompen

- Cada cambio parte de una issue con su especificación, plan y tareas.
- Se trabaja una tarea cada vez y la rama de integración es `staging`.
- Los cambios llegan a `main` mediante una pull request con merge commit.
- Los commits se escriben en inglés y siguen Conventional Commits.
- La documentación y las especificaciones se escriben en español; los identificadores de código y los títulos de issues, en inglés.
- No se commitean secretos, datos personales, resultados locales ni archivos generados por APM.
- Los cambios de alcance, tratamiento de datos o principios requieren actualizar primero [`CONSTITUTION.md`](CONSTITUTION.md).

## Qué cambios se aceptan

Se aceptan correcciones, mejoras acotadas, pruebas y documentación que respeten el alcance y las reglas de la constitución. Una funcionalidad nueva o un cambio en el tratamiento de datos necesita una issue aprobada antes de implementarse.

## Flujo de trabajo

1. Abre o elige una issue y acuerda su especificación, plan y tareas.
2. Trabaja en `staging` y mantén el cambio limitado a una tarea.
3. Implementa el cambio con pruebas y documentación proporcionales al riesgo.
4. Ejecuta las comprobaciones del proyecto.
5. Crea commits pequeños con mensajes Conventional Commits en inglés.
6. Abre una pull request de `staging` a `main`, enlaza la issue y explica qué cambió y cómo se verificó.
7. Incorpora la revisión y fusiona mediante merge commit.

## Comprobaciones antes de pedir revisión

```bash
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

## Cómo se escribe el código

Respeta las capas y las reglas de importación descritas en [`ARCHITECTURE.md`](ARCHITECTURE.md). Mantén el dominio independiente de infraestructura, coloca los adaptadores en `infrastructure` y usa `bootstrap` para montar los casos de uso.

## Licencia

El repositorio no incluye todavía un fichero `LICENSE`; no presupongas permisos de reutilización que no estén expresamente concedidos. Si se incorpora una licencia, deberá conservarse también la atribución de [`NOTICE`](../NOTICE).
