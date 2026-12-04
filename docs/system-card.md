<!-- setup-compliance sha256=4e19efca9fafa975e000b048bd6403d476a38f4a2a956620ad385711c3a215d8 -->
# System card

Fecha: 2026-12-04.

## Descripción del sistema

job-helper es una herramienta personal que cada día entrega hasta cinco ofertas de LinkedIn que encajan con el perfil de la persona usuaria. Lee LinkedIn en solo lectura desde un Chrome controlado, puntúa las ofertas con reglas fijas sobre el perfil y los criterios locales, recuerda el estado de cada oferta y muestra el resultado en un notebook. Se ejecuta en el ordenador de la persona, sin servidor.

El dominio puntúa cada oferta de 0 a 100 con seis subpuntuaciones y reglas fijas (palabras del perfil, nivel deseado, modalidad y ubicación, salario, confianza y tamaño de la empresa). El caso de uso `build_daily_shortlist` recoge ofertas con el freno y el presupuesto de volumen, descarta las ya vistas, rechazadas o solicitadas y devuelve hasta cinco. Guarda el perfil y cada oferta puntuada, entre en la lista o no, en una memoria semántica local y las marca `visto`. `build_purge_old_offers` suprime a mano las ofertas con más de 30 días y 5 años de bloqueo. Ningún comando ni interfaz los lanza todavía; el notebook está previsto en la issue #14.

Fuente: README.md; docs/ARCHITECTURE.md; entrevista (2026-12-04), issues #11 a #14

## Uso previsto y fuera de uso

- **Uso previsto:** ayudar a la persona a decidir en qué ofertas fijarse, sin repetir las que ya vio, rechazó o solicitó.
- **Usuarios:** una sola persona, la responsable del proyecto, en una actividad personal no profesional.
- **Fuera de uso:** iniciar sesión de forma automática; escribir en LinkedIn (mensajes, conexiones, candidaturas); uso multiusuario; puntuar o clasificar personas; ocultar la automatización ante LinkedIn.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; entrevista (2026-12-04)

## Modelos y datos

- **Modelos:** `text-embedding-3-small`, de un tercero, a través de la API de IA configurada, solo para los embeddings de la memoria semántica con Mem0. Mem0 se llama sin inferencia, no extrae hechos y no se usa el modelo de chat que su configuración exige (`AI_CHAT_MODEL`).
- **Datos:** el perfil y los criterios que escribe la persona; las ofertas públicas de LinkedIn que lee con su sesión. No hay datos de entrenamiento ni modelo propio, así que no hay `model-card` ni `data-card`.
- **Almacenamiento:** `data/` en local: un SQLite para el estado (`offer-state.sqlite`), el historial de Mem0 y un Qdrant propio en `127.0.0.1:6334` con datos en `data/mem0-qdrant` para los vectores. `saved_at` marca cuándo se guardó cada oferta.

Fuente: pyproject.toml; `src/job_helper/infrastructure/ai/`; entrevista (2026-12-04), issue #13

## Evaluación

- **Pruebas:** `uv run pytest`, sin red, sin LinkedIn y sin servicios reales, con dobles y datos ficticios. `uv run ruff check`, `uv run ruff format --check` y `uv run lint-imports` comprueban estilo y fronteras entre capas.
- **Supervisión humana:** la persona decide siempre qué ofertas mira y a cuáles aplica. El sistema no actúa sobre LinkedIn.
- **Registro local de trazas:** no hay monitoreo local declarado.

Fuente: AGENTS.md, sección «Comandos»; docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-04)

> **Hueco:** no hay métrica de calidad de la puntuación (por ejemplo, cuántas ofertas de la lista la persona considera útiles). Hay que definirla antes de usar la shortlist con datos reales.

## Limitaciones y riesgos

- La puntuación depende de la calidad del perfil y los criterios y de lo que LinkedIn muestre en cada página, sin garantías de que haya cinco ofertas buenas cada día.
- El HTML de LinkedIn puede cambiar y romper la extracción. Las reglas evitan depender de clases CSS, pero no son inmunes.
- LinkedIn puede detectar la automatización. El freno para la ejecución y exige desbloqueo manual.
- La memoria de ofertas solo se escribe: la lista no la lee. Una oferta pasados 30 días queda bloqueada y fuera del flujo normal, y a los 5 años de bloqueo solo desaparece si la persona ejecuta el borrado manual. El plazo de 5 años es una decisión del proyecto, no un plazo legal verificado.
- El envío del perfil y de las descripciones a la API de IA configurada depende de un contrato de encargo que la persona responsable aún no ha confirmado.
- El sistema no toma decisiones sobre personas: puntúa ofertas. Clasificación del AI Act, riesgos de datos y amenazas en [docs/ai-act.md](ai-act.md), [docs/dpia.md](dpia.md) y [docs/security.md](security.md).

Fuente: README.md, sección «Límites»; docs/ai-act.md; docs/dpia.md; docs/security.md

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
