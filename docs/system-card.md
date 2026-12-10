<!-- setup-compliance sha256=4e19efca9fafa975e000b048bd6403d476a38f4a2a956620ad385711c3a215d8 -->
# System card

Fecha: 2026-12-04. Actualizado: 2026-12-09 (issues #42 y #44).

## Descripción del sistema

job-helper es una herramienta personal que cada día entrega hasta cinco ofertas de LinkedIn que encajan con el perfil de la persona usuaria y, aparte, publica en Notion las ofertas nuevas de un Excel local que superan su umbral. Lee LinkedIn desde un Chrome controlado, donde solo escribe las palabras de la búsqueda en el cuadro de búsqueda y la envía. Puntúa las ofertas con reglas fijas sobre el perfil y los criterios locales, recuerda el estado de cada oferta, guarda cada oferta puntuada en un catálogo local y muestra el resultado en un notebook. Un segundo notebook, el chat de ofertas, responde con un modelo de Groq preguntas en lenguaje natural sobre ese catálogo. Un tercero prepara con Groq el CV adaptado y la carta de una oferta del catálogo. Se ejecuta en el ordenador de la persona, sin servidor.

El dominio puntúa cada oferta de 0 a 100 con seis subpuntuaciones y reglas fijas a partir del juicio de cobertura de habilidades que el modelo de Groq hizo de la oferta y se guardó (habilidades frente al stack del perfil, nivel deseado, modalidad y ubicación, salario, confianza y tamaño de la empresa). Casos de uso:

- `build_daily_shortlist`: recoge ofertas con el freno y el presupuesto de volumen, descarta las ya vistas, rechazadas o solicitadas, pide el juicio de cobertura de las ofertas nuevas y devuelve hasta cinco. Guarda el perfil y cada oferta puntuada, entre en la lista o no, en una memoria semántica local y en el catálogo, y las marca `visto`. Lo lanza `notebooks/daily_shortlist.ipynb`.
- `build_purge_old_offers`: suprime a mano, de la memoria y del catálogo, las ofertas con más de 30 días y 5 años de bloqueo.
- `build_find_offers` (issue #16): recibe una pregunta y hace que el modelo la convierta en un periodo y unos términos. Elige en el catálogo hasta cinco ofertas con código determinista y calcula el resumen (número, empresas, modalidades y rango salarial). Después hace que el modelo redacte el texto del resumen y una frase por oferta. Lo lanza `notebooks/offer_chat.ipynb`.
- `build_prepare_application`: para una oferta del catálogo, hace que el modelo redacte, en inglés y como texto estructurado (no LaTeX), el CV adaptado y la carta a partir del cuerpo de `master_cv.md` y del perfil, y otra llamada los revise contra las reglas de estilo. El código rechaza cifras que no estén en el master, el perfil ni los hechos fijados, convierte el texto en LaTeX con los caracteres especiales escapados, rellena en local el email y el teléfono en las plantillas y escribe `cv.tex`, `cover_letter.tex` y los borradores `cv.draft.tex` y `cover_letter.draft.tex` en `output/<external_id>/`. A Groq no llegan la cabecera del master ni el contacto. No sobrescribe documentos existentes salvo con `replace`. Lo lanza `notebooks/cv_cover_letter.ipynb`.
- `build_record_correction`: compara los borradores con los `.tex` que la persona editó y guarda cada par cambiado en `voice_corrections.jsonl`, con los marcadores en lugar del email y el teléfono. Los 3 pares más recientes por tipo se usan como ejemplos de su voz, solo con los fragmentos que cambiaron, en la siguiente preparación. No llama al modelo.
- `build_publish_offers` (issue #42): lee las ofertas de `Ofertas_AI.xlsx`, que deja otro agente en local, y las puntúa con la misma rúbrica. Publica en una base de Notion, sin tope por ejecución, las nuevas que superan `fit_threshold`, y guarda las puntuadas en el catálogo local. No abre LinkedIn ni usa Qdrant, Ollama ni Mem0. Su entry point `job-helper-publish-offers` lo lanza la persona o, desatendido cada día a las 10:30, un agente de `launchd` que genera `job-helper-schedule-offers` y que la persona carga con `launchctl`.

Fuente: README.md; docs/USAGE.md; docs/ARCHITECTURE.md; entrevista (2026-12-04), issues #11 a #14, #16 y #36

## Uso previsto y fuera de uso

- **Uso previsto:** ayudar a la persona a decidir en qué ofertas fijarse, sin repetir las que ya vio, rechazó o solicitó.
- **Usuarios:** una sola persona, la responsable del proyecto, en una actividad personal no profesional.
- **Fuera de uso:** editar o borrar filas de Notion, escribir en el Excel, publicar en una base de Notion ajena a la persona; iniciar sesión de forma automática; hacer clic en LinkedIn; escribir en LinkedIn fuera del cuadro de búsqueda (mensajes, conexiones, candidaturas); uso multiusuario; puntuar o clasificar personas; ocultar la automatización ante LinkedIn.

Fuente: docs/CONSTITUTION.md, sección «Alcance»; entrevista (2026-12-04)

## Modelos y datos

- **Modelos:** `qwen3-embedding:0.6b` (1024 dimensiones), de un tercero, ejecutado en local con Ollama, para los embeddings de la memoria semántica con Mem0 (Mem0 se llama sin inferencia, no extrae hechos y no usa el modelo de chat que su configuración exige). Un modelo de lenguaje servido por la API de Groq, que la persona elige en `AI_CHAT_MODEL` sin valor por defecto, juzga la cobertura de las habilidades de cada oferta nueva a partir de su título, su descripción y el texto de «Dominado» y «En aprendizaje» del perfil, sin «Qué busco» ni el resto, atiende el chat de ofertas y redacta el CV y la carta; `stack_fit` usa el juicio guardado y es determinista. El modelo no tiene herramientas ejecutables ni acceso a ficheros. La salida del juicio se valida y solo sirve para puntuar; la del chat se valida y se muestra.
- **Datos:** el perfil y los criterios que escribe la persona; las ofertas públicas de LinkedIn que lee con su sesión; las ofertas del Excel local, redactadas por otro agente. No hay datos de entrenamiento ni modelo propio, así que no hay `model-card` ni `data-card`.
- **Datos hacia Groq:** para el juicio, título y descripción de cada oferta nueva y el texto de «Dominado» y «En aprendizaje»; en el chat, la pregunta y la fecha de hoy para interpretar y, para redactar, la pregunta y, por cada oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, más los hechos del resumen. Nunca `hiring_contact`; el chat no envía descripciones, URL ni el perfil. En la publicación del Excel, título y descripción de cada oferta nueva (descripción detallada, requisitos y barreras, condiciones, herramientas y experiencia, o sin fila de descripción, herramientas, experiencia y funciones principales) y el texto de «Dominado» y «En aprendizaje». Los datos salen del ordenador y del EEE (Groq declara almacenar en Estados Unidos); las condiciones de Groq están pendientes de verificar.
- **Datos hacia Groq en el CV y la carta:** título, empresa y descripción de la oferta; el cuerpo del CV maestro, sin su cabecera; las secciones del perfil de `PROFILE_HEADINGS` en `build_prepare_application.py`; hechos fijados, límite de afirmaciones y reglas de estilo; y hasta tres pares de voz por tipo, solo con los fragmentos que cambiaron. Nunca el email, el teléfono, el contacto compuesto, `hiring_contact`, la URL de la oferta ni los enlaces de la cabecera del master. La salida se trata como dato no fiable: se valida su forma (texto estructurado en inglés, no LaTeX) y sus cifras y se muestra como texto generado por un modelo.
- **Datos hacia Notion (issue #42):** por oferta publicada, directamente por su API REST y por HTTPS: título, empresa, ubicación, modalidad, URL, puntuación total, las seis subpuntuaciones, fuente, posición, estado, señales de confianza y una nota. No salen la descripción, el perfil ni `hiring_contact`. El token `NOTION_API_TOKEN` va solo en `.env`. El adaptador crea filas y no edita ni borra. Las condiciones de Notion (contrato de encargo, Data Privacy Framework y, si no está certificado, cláusulas tipo del art. 46.2.c) están pendientes de que la persona responsable las verifique antes de usar datos reales.
- **Almacenamiento:** `PERSONAL_DATA_DIR` (CV, perfil, criterios y `voice_corrections.jsonl`), `output/` (documentos y borradores de cada candidatura) y `data/` en local, todo fuera de git. En `data/`: un SQLite para el estado (`offer-state.sqlite`), un SQLite para el catálogo de ofertas (`offer-catalog.sqlite`, también con las del Excel), el historial de Mem0 y un Qdrant propio en `127.0.0.1:6334` con datos en `data/mem0-qdrant` para los vectores, en la colección `job_helper_qwen3` (la anterior `job_helper`, si existe, solo se lee y se borra). `saved_at` marca cuándo se guardó cada oferta. Borrar `output/<external_id>/` suprime el CV, la carta y los borradores de esa oferta, y borrar `voice_corrections.jsonl` suprime los pares de voz; ninguno tiene plazo automático.

Fuente: pyproject.toml; `src/job_helper/infrastructure/ai/`; entrevista (2026-12-04), issues #13, #16 y #36

## Evaluación

- **Pruebas:** `uv run pytest`, sin red, sin LinkedIn y sin servicios reales, con dobles y datos ficticios. `uv run ruff check`, `uv run ruff format --check` y `uv run lint-imports` comprueban estilo y fronteras entre capas.
- **Supervisión humana:** la persona decide siempre qué ofertas mira y a cuáles aplica. En LinkedIn, el sistema busca, abre ofertas, hace scroll y las lee; lo único que escribe son las palabras de la búsqueda en el cuadro de búsqueda, que envía. No hace clic, no aplica a ofertas, no envía mensajes y no inicia sesión.
- **Registro local de trazas:** no hay monitoreo local declarado.

Fuente: AGENTS.md, sección «Comandos»; docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-04)

> **Hueco:** no hay métrica de calidad de la puntuación (por ejemplo, cuántas ofertas de la lista la persona considera útiles). Hay que definirla antes de usar la shortlist con datos reales.

## Limitaciones y riesgos

- La puntuación depende de la calidad del perfil y los criterios y de lo que LinkedIn muestre en cada página, sin garantías de que haya cinco ofertas buenas cada día.
- El HTML de LinkedIn puede cambiar y romper la extracción. Las reglas evitan depender de clases CSS, pero no son inmunes.
- LinkedIn puede detectar la automatización. El freno para la ejecución y exige desbloqueo manual.
- La memoria de ofertas solo se escribe: la lista no la lee. Una oferta pasados 30 días queda bloqueada y fuera del flujo normal, y a los 5 años de bloqueo solo desaparece si la persona ejecuta el borrado manual. El plazo de 5 años es una decisión del proyecto, no un plazo legal verificado.
- El envío del stack del perfil, de las descripciones y de los datos del chat a Groq, y el de los campos de oferta a Notion, dependen de un contrato de encargo y de unas garantías de transferencia que la persona responsable aún no ha confirmado.
- La publicación del Excel depende de que la base de Notion tenga el esquema esperado y la propiedad «Nota», de que el Excel esté bien formado y de que la persona no lance dos ejecuciones a la vez: pueden duplicar una fila. Las filas de Notion se acumulan sin plazo hasta que la persona las borra. La ejecución desatendida de `launchd` corre sin que nadie mire el resultado: sus logs en `data/` llevan recuentos y, si falla, un mensaje fijo; los errores de lectura de `criteria.yaml` y `profile.md` nombran la ruta de esos ficheros, no datos de ofertas; un error no capturado fuera de `publish_offers` (por ejemplo de `uv`) iría con su traza a `data/publish-offers.err.log`, que puede incluir rutas pero no el token ni datos de oferta. Si el Mac estaba dormido a las 10:30, `launchd` recupera la ejecución al despertar; si estaba apagado, no corre hasta las 10:30 del día siguiente.
- La lista diaria necesita Ollama y Qdrant en marcha; los límites de uso de Groq pueden alargarla o terminarla en error sin guardar nada.
- El chat usa un modelo de lenguaje: puede interpretar mal la pregunta o redactar una frase que no encaje con la oferta. El código fija qué ofertas salen, su orden y los hechos del resumen, y descarta una frase para un ID que no se mostró. Cada respuesta lleva la marca «Texto generado por un modelo de IA (Groq)». La persona no debe poner datos personales de terceros en la pregunta; el código no lo comprueba.
- El CV y la carta los redacta un modelo y pueden equivocarse o no sonar como la persona: debe revisarlos y editarlos antes de enviarlos. El código fija los hechos y bloquea cifras sin respaldo, pero no verifica el resto de afirmaciones. El notebook avisa de marcadores `%%…%%` sin sustituir en los `.tex`, de documentos ya existentes y de «sin cambios». El CV y el perfil salen hacia Groq con las mismas condiciones pendientes de verificar.
- El catálogo empieza vacío y solo lo llenan, desde este cambio, la lista diaria y `build_publish_offers` con las ofertas del Excel; el chat no ve ofertas anteriores ni las bloqueadas por el plazo de 30 días.
- Las posiciones ante el art. 50 del AI Act (solo usuaria y excepciones del art. 50.1 y 50.2) son decisión de la persona responsable y los textos no las confirman; ver [docs/ai-act.md](ai-act.md).
- El sistema no toma decisiones sobre personas: puntúa ofertas. Clasificación del AI Act, riesgos de datos y amenazas en [docs/ai-act.md](ai-act.md), [docs/dpia.md](dpia.md) y [docs/security.md](security.md).

Fuente: docs/USAGE.md, sección «Límites»; docs/ai-act.md; docs/dpia.md; docs/security.md

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
