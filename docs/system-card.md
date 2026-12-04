<!-- setup-compliance sha256=4e19efca9fafa975e000b048bd6403d476a38f4a2a956620ad385711c3a215d8 -->
# System card

Fecha: 2026-12-04.

## Descripción del sistema

job-helper es una herramienta personal que cada día entrega hasta cinco ofertas de LinkedIn que encajan con el perfil de la persona usuaria. Lee LinkedIn en solo lectura desde un Chrome controlado, puntúa las ofertas con reglas fijas sobre el perfil y los criterios locales, recuerda el estado de cada oferta y muestra el resultado en un notebook. Se ejecuta en el ordenador de la persona, sin servidor.

Hoy existen el dominio (oferta, criterios, filtro de exclusión, deduplicación, presupuesto de volumen y ritmo humano) y el lector de `criteria.yaml`. También existen la sesión de Chrome con un perfil dedicado y el puerto de depuración solo en 127.0.0.1, el modo manual de primer login, el freno, el bloqueo y el log por ejecución. La recolección de ofertas (`LinkedInOfferSource`, issue #12) navega con el freno y el presupuesto de volumen; ningún caso de uso la conecta todavía. La shortlist, la memoria y el notebook están previstos en las issues #13 y #14.

Fuente: README.md; docs/ARCHITECTURE.md; entrevista (2026-12-04), issues #11 a #14

## Uso previsto y fuera de uso

- **Uso previsto:** ayudar a la persona a decidir en qué ofertas fijarse, sin repetir las que ya vio, rechazó o solicitó.
- **Usuarios:** una sola persona, la responsable del proyecto, en una actividad personal no profesional.
- **Fuera de uso:** iniciar sesión de forma automática; escribir en LinkedIn (mensajes, conexiones, candidaturas); uso multiusuario; puntuar o clasificar personas; ocultar la automatización ante LinkedIn.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; entrevista (2026-12-04)

## Modelos y datos

- **Modelos:** ninguno hoy. Previsto (issue #13): `text-embedding-3-small`, de un tercero, a través de la API de OpenCode, para los embeddings de la memoria semántica con Mem0. Mem0 se llama sin inferencia y no extrae hechos.
- **Datos:** el perfil y los criterios que escribe la persona; las ofertas públicas de LinkedIn que lee con su sesión. No hay datos de entrenamiento ni modelo propio, así que no hay `model-card` ni `data-card`.
- **Almacenamiento:** `data/` en local, un SQLite para el estado y un Qdrant local en 127.0.0.1 para los vectores.

Fuente: pyproject.toml (sin dependencias de IA hoy); entrevista (2026-12-04), issue #13

> **Hueco:** el uso de embeddings aún no existe en el código.

## Evaluación

- **Pruebas:** `uv run pytest`, sin red, sin LinkedIn y sin servicios reales, con dobles y datos ficticios. `uv run ruff check`, `uv run ruff format --check` y `uv run lint-imports` comprueban estilo y fronteras entre capas.
- **Supervisión humana:** la persona decide siempre qué ofertas mira y a cuáles aplica. El sistema no actúa sobre LinkedIn.
- **Registro local de trazas:** no hay monitoreo local declarado.

Fuente: AGENTS.md, sección «Comandos»; docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-04)

> **Hueco:** no hay métrica de calidad de la puntuación (por ejemplo, cuántas ofertas de la lista la persona considera útiles). Hay que definirla cuando exista la shortlist.

## Limitaciones y riesgos

- La puntuación depende de la calidad del perfil y los criterios y de lo que LinkedIn muestre en cada página, sin garantías de que haya cinco ofertas buenas cada día.
- El HTML de LinkedIn puede cambiar y romper la extracción. Las reglas evitan depender de clases CSS, pero no son inmunes.
- LinkedIn puede detectar la automatización. El freno para la ejecución y exige desbloqueo manual.
- El sistema no toma decisiones sobre personas: puntúa ofertas. Clasificación del AI Act, riesgos de datos y amenazas en [docs/ai-act.md](ai-act.md), [docs/dpia.md](dpia.md) y [docs/security.md](security.md).

Fuente: README.md, sección «Límites»; docs/ai-act.md; docs/dpia.md; docs/security.md

> **Hueco:** las limitaciones de la memoria semántica (por ejemplo, ofertas obsoletas de más de 30 días) se documentarán al implementar la issue #13.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
