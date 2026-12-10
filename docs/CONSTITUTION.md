# Constitución

## Objetivo

Recibir cada día, solo para mí, las ofertas que mejor encajan con mi perfil, sin repetir las que ya vi: las 5 mejores de LinkedIn en un notebook y todas las nuevas que superan el umbral de un Excel local en una base de Notion.

## Alcance

- **Dentro:** leer LinkedIn con pausas humanas, escribiendo solo las palabras de la búsqueda en su cuadro de búsqueda; juzgar con un modelo de lenguaje de Groq qué habilidades exige cada oferta nueva y si mi stack las cubre, y puntuar las ofertas de forma determinista a partir de ese juicio guardado y de mis criterios locales; recordar el estado de cada oferta; guardar una memoria semántica local y un catálogo local de las ofertas puntuadas; responder en un notebook a preguntas sobre ese catálogo con ese mismo proveedor; mostrar el resultado en notebooks.
- **Dentro (CV y carta):** preparar, para una oferta del catálogo, el CV adaptado y la carta de presentación con Groq a partir de mi CV maestro (`master_cv.md`), mis plantillas LaTeX y mi perfil, con salida en `.tex` y en inglés; rellenar mi email y mi teléfono solo en local; guardar mis correcciones a los documentos como ejemplos de mi voz. Escribe solo en `output/` y en mi carpeta de datos personales; no envía nada a ningún tercero salvo a Groq.
- **Dentro (Excel y Notion):** leer `Ofertas_AI.xlsx`, un Excel local que deja otro agente, sin escribir en él ni bloquearlo; descartar las ofertas cerradas, las de agencia y las que incumplen mis criterios; puntuarlas con el mismo juicio de Groq y la misma rúbrica; publicar en Notion, con la API y un token de integración, todas las nuevas que superan `fit_threshold`, sin tope; programar esa ejecución cada día con `launchd`. Esta tarea no abre LinkedIn ni Chrome.
- **Fuera:** buscar ofertas en Google o en la web; iniciar sesión de forma automática; hacer clic en LinkedIn; escribir en LinkedIn fuera del cuadro de búsqueda (mensajes, conexiones, candidaturas); uso multiusuario; ocultar la automatización ante LinkedIn; escribir en Notion algo distinto de crear filas nuevas (el código no edita ni borra filas ni cambia el esquema de la base); sincronizar el estado de Notion de vuelta al almacén local; usar los puntos del otro agente.

## Principios

- Solo lectura en LinkedIn, con una única excepción: escribir las palabras de la búsqueda en el cuadro de búsqueda y enviarla. Sigue prohibido hacer clic, aplicar a ofertas, enviar mensajes e iniciar sesión.
- El freno de emergencia nunca se desbloquea solo: lo borra la persona a mano.
- El perfil, los criterios y los datos se guardan en local y fuera de git. Para el modelo, solo salen datos hacia una API externa, la de Groq:
  - Para juzgar la cobertura de habilidades recibe el título y la descripción de cada oferta nueva y el texto de las secciones «Dominado» y «En aprendizaje» del perfil (sin «Qué busco» ni el resto del perfil). `stack_fit` es determinista sobre el juicio guardado.
  - Para el chat recibe la pregunta, la fecha de hoy, por oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, y los hechos del resumen (se calculan sobre todas las coincidencias). El chat no envía descripciones, URL ni el perfil.
  - Para el CV y la carta recibe el título, la empresa y la descripción de la oferta; el cuerpo de mi CV maestro, sin su cabecera de contacto; el texto de las secciones del perfil que fija `PROFILE_HEADINGS` en `build_prepare_application.py` (Resumen, Experiencia, Stack, Dominado, En aprendizaje e Idiomas, sin «Qué busco»); los hechos fijados y las reglas de estilo; y hasta tres pares (borrador, versión final) de mis correcciones por tipo de documento, solo con los fragmentos que cambiaron y con marcadores en lugar de mi email y mi teléfono. Nunca recibe mi email, mi teléfono, la cabecera ni los enlaces de mi CV maestro ni la URL de la oferta. El texto sale en inglés.
  - Nunca recibe `hiring_contact`.
- Hacia Notion, a través de su API y solo desde el adaptador de Notion, salen por cada oferta publicada: título, empresa, ubicación, modalidad, URL, puntuación total y las seis subpuntuaciones, fuente (LinkedIn o Web), posición, estado, señales de confianza y una nota («Por verificar», «sin descripción detallada»). Nunca salen la descripción, el perfil ni el contacto. El token de integración (`NOTION_API_TOKEN`) vive solo en `.env`.
- A Groq, además, va el texto que forma la descripción de cada oferta del Excel (descripción detallada, requisitos y barreras, condiciones, herramientas y experiencia requerida), junto con el título y el texto de «Dominado» y «En aprendizaje» del perfil.
- Las filas de Notion no tienen plazo automático: ningún código las borra y las borro yo a mano. Sin tope por ejecución, se acumulan hasta entonces.
- El email y el teléfono del CV viven solo en `.env` (`CV_EMAIL`, `CV_PHONE`) y en los `.tex` que se generan en local. Un documento ya generado no se sobrescribe sin pedirlo (`replace`). Los pares de voz (`voice_corrections.jsonl`), el CV, `output/` y `datos personales/` van fuera de git.
- Los embeddings se calculan en local con Ollama, que no se usa para nada más.
- Ningún secreto ni dato personal aparece en logs ni en mensajes de error.
- El dominio no hace entrada ni salida.
- Los tests no usan red, LinkedIn ni servicios reales.
- La solución más simple que cumpla la issue.

## Datos personales

- **Rol en el tratamiento:** responsable.
- **Interesados:** yo, como persona usuaria (mi CV y mi perfil incluyen datos de empleo y de contacto), y las personas reclutadoras cuyo nombre y cargo aparecen en las ofertas públicas de LinkedIn o puedan aparecer en las descripciones del Excel. No hay menores de 14 años.
- **Categorías especiales:** no.
- **Estado de la DPIA:** pendiente (ver [docs/dpia.md](dpia.md)). Este documento no certifica cumplimiento.
- **Base jurídica:** interés legítimo (RGPD 6.1.f) para los datos de las personas reclutadoras, sin apoyarme en la exención de actividad personal o doméstica (RGPD 2.2.c). Ponderación: la finalidad es legítima (revisar ofertas públicas de mi búsqueda de empleo); el tratamiento es necesario y mínimo (a Notion no van descripción, perfil ni contacto, y `hiring_contact` no se guarda ni se envía); y los datos de las personas reclutadoras son marginales y de contexto profesional.
- **Encargados:** Groq (juicio de cobertura, chat y redacción del CV y la carta) y Notion (filas de la lista), cada uno con su contrato de encargo (RGPD 28.3). Anthropic no trata datos de oferta en la publicación a Notion (sin MCP ni `claude -p`).
- **Pendientes de la persona responsable:** antes de usar datos reales, (1) revisar el contrato de encargo (DPA) de Groq y el de Notion para el plan que uso; (2) comprobar en la lista oficial del EU-US Data Privacy Framework (Decisión (UE) 2023/1795) si Groq y Notion están certificados; y (3) si alguno no lo está, exigir cláusulas tipo (RGPD 46.2.c) en su DPA. Nada de esto está verificado hoy ni lo comprueban el código ni los agentes. Las excepciones del RGPD 49 no son un cauce habitual.
