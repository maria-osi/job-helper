<!-- setup-compliance sha256=4e19efca9fafa975e000b048bd6403d476a38f4a2a956620ad385711c3a215d8 -->
# System card

Fecha: 2026-12-04.

## Descripción del sistema

job-helper es una herramienta personal que selecciona hasta cinco ofertas de LinkedIn, InfoJobs y tableros públicos de empresas. Puntúa con reglas fijas y puede publicar el resumen en Notion. Se ejecuta en el ordenador de la persona, sin servidor.

Hoy existen los filtros, el scoring determinista, la selección del top 5, LinkedIn, InfoJobs, Greenhouse, Lever, Ashby y la salida idempotente de Notion. También existen la sesión de Chrome, el freno, el bloqueo y el log. El estado, la memoria semántica, la CLI y el notebook siguen pendientes.

Fuente: README.md; docs/ARCHITECTURE.md; entrevista (2026-12-04), issues #11 a #14

## Uso previsto y fuera de uso

- **Uso previsto:** ayudar a la persona a decidir en qué ofertas fijarse, sin repetir las que ya vio, rechazó o solicitó.
- **Usuarios:** una sola persona, la responsable del proyecto, en una actividad personal no profesional.
- **Fuera de uso:** iniciar sesión de forma automática; escribir en LinkedIn (mensajes, conexiones, candidaturas); uso multiusuario; puntuar o clasificar personas; ocultar la automatización ante LinkedIn.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; entrevista (2026-12-04)

## Modelos y datos

- **Modelos:** ninguno hoy. Previsto (issue #13): `text-embedding-3-small`, de un tercero, a través de la API de OpenCode, para los embeddings de la memoria semántica con Mem0. Mem0 se llama sin inferencia y no extrae hechos.
- **Datos:** perfil y criterios locales; ofertas públicas de los portales configurados; y en Notion solo el resumen puntuado. No hay datos de entrenamiento ni modelo propio.
- **Almacenamiento:** `data/` en local, un SQLite para el estado y un Qdrant local en 127.0.0.1 para los vectores.

Fuente: pyproject.toml (sin dependencias de IA hoy); entrevista (2026-12-04), issue #13

> **Hueco:** el uso de embeddings aún no existe en el código.

## Evaluación

- **Pruebas:** `uv run pytest`, sin red, sin LinkedIn y sin servicios reales, con dobles y datos ficticios. `uv run ruff check`, `uv run ruff format --check` y `uv run lint-imports` comprueban estilo y fronteras entre capas.
- **Supervisión humana:** la persona decide siempre qué ofertas mira y a cuáles aplica. El sistema no actúa sobre LinkedIn.
- **Registro local de trazas:** no hay monitoreo local declarado.

Fuente: AGENTS.md, sección «Comandos»; docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-04)

> **Hueco:** no hay métrica de calidad de la puntuación (por ejemplo, cuántas ofertas del top 5 la persona considera útiles).

## Limitaciones y riesgos

- La puntuación depende de la calidad del perfil y los criterios y de lo que LinkedIn muestre en cada página, sin garantías de que haya cinco ofertas buenas cada día.
- El HTML de LinkedIn puede cambiar y romper la extracción. Las reglas evitan depender de clases CSS, pero no son inmunes.
- LinkedIn puede detectar la automatización. El freno para la ejecución y exige desbloqueo manual.
- El sistema no toma decisiones sobre personas: puntúa ofertas. Clasificación del AI Act, riesgos de datos y amenazas en [docs/ai-act.md](ai-act.md), [docs/dpia.md](dpia.md) y [docs/security.md](security.md).

Fuente: README.md, sección «Límites»; docs/ai-act.md; docs/dpia.md; docs/security.md

> **Hueco:** las limitaciones de la memoria semántica (por ejemplo, ofertas obsoletas de más de 30 días) se documentarán al implementar la issue #13.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
