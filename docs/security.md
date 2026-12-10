<!-- setup-compliance sha256=8af6fc762ecc33721709e83e86885577af8e976b8ae41ad48d51af98c6c171d1 -->
# Threat model

Fecha: 2026-12-04. Actualizado: 2026-12-10 (el puerto de depuración de Chrome sigue abierto ante una señal de riesgo).

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Sesión de LinkedIn (cookie `li_at` y perfil de Chrome dedicado) | `.job-helper/chrome-profile`, fuera de git | Da acceso a la cuenta de LinkedIn de la persona |
| `CV_EMAIL` y `CV_PHONE` | `.env`, fuera de git | Son el email y el teléfono de la persona; se tratan como secretos: no van al modelo ni a los logs, y solo se escriben en los `.tex` locales |
| `master_cv.md`, `cv_template.tex`, `cover_letter_template.tex`, `output/<external_id>/` y `voice_corrections.jsonl` | `PERSONAL_DATA_DIR` y `output/`, fuera de git | El CV maestro, las plantillas, el CV y la carta (`.tex`), sus borradores y los pares (borrador, versión final) de la voz de la persona. Son sus datos personales. La cabecera de contacto del master no sale del adaptador de lectura. Los pares no llevan email ni teléfono. Sin plazo automático: se borra `output/<external_id>/` o `voice_corrections.jsonl` a mano |
| `AI_API_KEY` y `GITHUB_TOKEN` | `.env`, fuera de git | Dan acceso a la API de Groq (juicio de cobertura y chat, con límites de uso o coste según la cuenta) y al repositorio |
| `NOTION_API_TOKEN` y el ID del data source | `.env`, fuera de git | El token permite leer el esquema y crear filas en la base de Notion compartida con la integración; el ID identifica esa base |
| `Ofertas_AI.xlsx` | Ruta de `OFFERS_XLSX_PATH`, local, fuera de git | Lo deja otro agente; contiene ofertas y descripciones que pueden nombrar a personas reclutadoras |
| Filas de Notion | Base de Notion de la persona | Guardan título, empresa, URL y puntuaciones de las ofertas publicadas; se acumulan hasta que la persona las borra |
| Perfil y criterios | `profile.md` y `criteria.yaml`, fuera de git | Son datos personales de la persona usuaria y salen en parte a la API |
| Estado de ofertas, memoria semántica, log de ejecuciones y fichero de bloqueo | `data/`, fuera de git | Guardan qué ofertas se vieron, el catálogo de ofertas (`offer-catalog.sqlite`), descripciones, vectores (también los de la colección anterior `job_helper`, si existe) y señales de riesgo |
| Cuenta de LinkedIn | LinkedIn | Un patrón de uso sospechoso puede limitarla o cerrarla |
| Nombre y cargo de personas reclutadoras | Memoria del proceso, solo durante la ejecución | Son datos de terceros |

Fuente: docs/CONSTITUTION.md; docs/USAGE.md; .gitignore; entrevista (2026-12-04), issues #11 a #13, #16 y #36

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Persona usuaria | Total, en su ordenador | Ver sus cinco ofertas diarias |
| LinkedIn | Ve las páginas que se cargan, la búsqueda que se teclea y su ritmo | Detectar automatización y proteger la plataforma |
| Groq y sus subencargados | Reciben el título y la descripción de las ofertas nuevas con el texto de «Dominado» y «En aprendizaje», sin «Qué busco» ni el resto del perfil (juicio de cobertura); y la pregunta del chat, la fecha, por oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, y los hechos del resumen (se calculan sobre todas las coincidencias) | Prestar el servicio del modelo de lenguaje |
| Groq (CV y carta) | Recibe título, empresa y descripción de la oferta, el cuerpo del CV maestro sin su cabecera, secciones del perfil, y los pares de voz (solo fragmentos cambiados); no recibe email, teléfono, contacto compuesto, enlaces de la cabecera, contacto de la oferta ni URL | Redactar el CV y la carta |
| Notion | Recibe por su API, por oferta publicada, título, empresa, ubicación, modalidad, URL, puntuaciones, fuente, posición, estado, señales y nota; no la descripción, el perfil ni `hiring_contact` | Prestar el servicio de la base de datos |
| Autoras y autores de ofertas | Controlan el texto de las descripciones | Pueden incluir texto malicioso o engañoso |
| Otro proceso o persona con acceso a la máquina | Lectura de ficheros locales | Robar sesión, claves o datos |
| Dependencias de terceros | Se ejecutan en el proceso | Un paquete comprometido leería datos y claves |

Fuente: docs/USAGE.md; entrevista (2026-12-04), issues #11 a #13 y #16

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones: una descripción de oferta o la pregunta incluye texto que intenta dar órdenes a un modelo | Perfil, memoria, claves | La puntuación es determinista a partir del juicio guardado y trata el texto como datos. Mem0 se llama sin inferencia y no ejecuta instrucciones. El modelo de Groq recibe la descripción y el stack para juzgar la cobertura: su respuesta se valida como lista de habilidades con cobertura `full`, `partial` o `none` (un valor desconocido la invalida), se normaliza (máximo 30) y solo se usa para puntuar, sin ejecutarse. El chat no envía descripciones, perfil ni `hiring_contact`; el modelo no tiene herramientas ejecutables ni acceso a ficheros (se pide un objeto JSON que no se ejecuta); su salida es dato no fiable que solo se muestra, no se ejecuta ni se escribe en disco, y un ID que no corresponde a una oferta mostrada se descarta. El código valida la consulta que devuelve el modelo (periodo y términos) y no la corrige. Si se añaden herramientas o un agente, hay que repetir este análisis |
| T-02 | Fuga de datos por las respuestas o por el envío: el perfil, las descripciones o `hiring_contact` salen de la máquina hacia donde no deben o aparecen en errores | Perfil, descripciones, `hiring_contact`, `AI_API_KEY` | Para el modelo solo salen datos hacia Groq (y los campos de oferta de la publicación hacia Notion, ver T-08): título y descripción de las ofertas nuevas con el texto de «Dominado» y «En aprendizaje», sin «Qué busco» ni el resto del perfil, y, en el chat, la pregunta, la fecha, los campos mínimos de las ofertas mostradas y los hechos del resumen. Van por HTTPS a una URL fija en el código, sin seguir redirecciones y con tiempo máximo de espera. Para el CV y la carta, `WriteRequest` no tiene campo para email, teléfono, contacto ni URL: el email y el teléfono se rellenan en local en las plantillas y los pares de voz se guardan con los marcadores (`%%EMAIL%%`, `%%PHONE%%`, `%%CONTACT%%`), no con los valores; el modelo no emite LaTeX y el código escapa su texto. Los embeddings se calculan en Ollama local: la configuración exige una URL de loopback, el cliente ignora los proxies del entorno, no sigue redirecciones y no envía `AI_API_KEY`. `hiring_contact` no sale. La telemetría de Mem0 se desactiva. Los errores de memoria, de configuración, de catálogo y del modelo nombran la variable o dan un mensaje fijo, nunca el valor, la clave, la pregunta ni las respuestas, y se relanzan sin la causa encadenada; los logs no llevan valores. La pregunta puede contener datos de terceros que escriba la persona: el notebook lo avisa y el código no lo analiza |
| T-03 | Envenenamiento de datos: ofertas manipuladas alteran la memoria o la lista | Memoria semántica, lista diaria | La lista se puntúa con reglas fijas sobre perfil y criterios. La shortlist escribe la memoria de ofertas pero no la lee. Los filtros de exclusión descartan ofertas que incumplen los criterios |
| T-04 | LinkedIn detecta la automatización y limita o cierra la cuenta | Cuenta de LinkedIn | Solo lectura salvo las palabras de la búsqueda, que se escriben en el cuadro de búsqueda y se envían (sin clics, candidaturas, mensajes ni inicio de sesión), pausas con `HumanPacer` (también entre carácter y carácter al teclear), topes duros de 3 búsquedas, 30 ofertas y 3 perfiles, y un freno que para ante CAPTCHA, actividad inusual o cierre de sesión (también en iframes visibles, salvo la telemetría conocida) y bloquea hasta que la persona borre `data/run-block`. Ante la señal deja Chrome abierto para que la persona resuelva la verificación; las URLs de los iframes solo viven en memoria y no se guardan. El freno (`RunBrake`), el bloqueo y el log por ejecución existen desde la issue #11; los topes duros, las pausas y la recolección (`LinkedInOfferSource`) existen desde la issue #12; el tecleo de la búsqueda, desde la issue #34. `notebooks/daily_shortlist.ipynb` lanza la ejecución diaria, que crea un freno por ejecución |
| T-05 | Robo de la sesión de LinkedIn o de las claves | Sesión, `.env` | Perfil de Chrome dedicado en `.job-helper/chrome-profile` y fuera de git. El puerto de depuración solo escucha en 127.0.0.1 y solo mientras corre la sesión (`ChromeSession`, issue #11); ante una señal de riesgo Chrome sigue abierto y el puerto sigue escuchando solo en 127.0.0.1 hasta que la persona cierra Chrome (`keep_open` solo borra `data/chrome-port`). Ningún log, error ni traza lleva la cookie ni las claves, y el log conserva solo las rutas `/jobs/search/` y `/jobs/view/<id>` numérico y reduce cualquier otra a su primer segmento, así que no queda ningún alias |
| T-06 | Qdrant, Ollama o el puerto de Chrome quedan expuestos fuera del ordenador | Memoria, sesión | Qdrant y el puerto de Chrome escuchan solo en 127.0.0.1. El puerto de Chrome se cierra al terminar la sesión (existe desde la issue #11), salvo ante una señal de riesgo: Chrome sigue abierto y el puerto sigue escuchando solo en 127.0.0.1 hasta que la persona cierra Chrome. El Qdrant de la memoria (`127.0.0.1:6334`, datos en `data/mem0-qdrant`) lo valida la configuración: rechaza un host que no sea 127.0.0.1 o localhost (issue #13). El servidor debe arrancarse con ese volumen y publicando el puerto solo en 127.0.0.1. Para Ollama la configuración rechaza una URL que no sea de loopback (issue #36); que el servidor no escuche fuera del ordenador depende de cómo se arranque |
| T-07 | Un paquete de terceros comprometido | Todos | Dependencias con versión mínima en `pyproject.toml` y lockfile de uv. Groq se llama con `urllib`, sin SDK |
| T-08 | Fuga o uso indebido del token de Notion: el token o el contenido de una respuesta aparece en un error, un log, el plist o la salida, o alguien con el token crea filas en la base | `NOTION_API_TOKEN`, ID del data source, filas de Notion | El token va solo en `.env` y se lee con `uv run --env-file .env`: no entra en el plist de `launchd`, en los errores ni en la salida. Los errores técnicos de la publicación y de la programación tienen mensaje fijo y no encadenan la causa; la salida y los logs de `data/` llevan recuentos y, si falla, un mensaje fijo; los errores de lectura de `criteria.yaml` y `profile.md` nombran la ruta de esos ficheros, no datos de ofertas; un error no capturado fuera de `publish_offers` (por ejemplo de `uv`) iría con su traza a `data/publish-offers.err.log`, que puede incluir rutas pero no el token ni datos de oferta. La URL base de Notion es una constante del código, sin redirecciones y con tiempo máximo de espera; el adaptador solo lee el esquema, consulta por URL y crea páginas, sin editar ni borrar. Se recomienda dar a la integración solo las capacidades de leer e insertar contenido |
| T-09 | Ejecución desatendida con `launchd`: dos ejecuciones simultáneas pueden duplicar filas, un fallo pasa sin que nadie lo vea o el plist se altera para lanzar otro comando | Filas de Notion, plist, logs | La programación lanza una sola ejecución a las 10:30; `job-helper-schedule-offers` no ejecuta `launchctl` y no sobrescribe un plist existente sin `--force`. Los logs `data/publish-offers.out.log` y `data/publish-offers.err.log` registran recuentos y, si falla, un mensaje fijo (detalle en T-08), para que la persona los revise. La persona no debe lanzar la publicación a mano mientras corre otra. Un plist en `~/Library/LaunchAgents/` lo puede cambiar quien tenga acceso a la cuenta del usuario, y esto queda fuera del proyecto |

Fuente: docs/USAGE.md; pyproject.toml; entrevista (2026-12-04), issues #11 a #13 y #16

> **Hueco:** T-07 no tiene una mitigación activa de revisión de dependencias (auditoría, fijado por hash). Queda como práctica por definir.

## Riesgo residual

- LinkedIn puede detectar la automatización: el proyecto no oculta que usa un navegador controlado, y las pausas solo evitan un ritmo de intervalos fijos.
- Las condiciones de Groq (contrato de encargo, subencargados, conservación, entrenamiento y garantías de la transferencia fuera del EEE; Groq declara almacenar en Estados Unidos) están pendientes de que la persona responsable las verifique antes de usar datos reales.
- Las condiciones de Notion (contrato de encargo, Data Privacy Framework y, si no está certificado, cláusulas tipo del art. 46.2.c) están pendientes de que la persona responsable las verifique antes de usar datos reales. Las filas de Notion se acumulan sin plazo hasta que la persona las borra.
- El modelo puede dar una frase equivocada o inventada; el código fija qué ofertas salen y descarta frases de IDs no mostrados, pero no comprueba que el texto sea cierto.
- El cifrado del disco y el acceso físico a la máquina quedan fuera del proyecto.

Fuente: docs/USAGE.md, sección «Límites»; entrevista (2026-12-04)

> **Hueco:** la aceptación de estos riesgos residuales está pendiente de que la persona responsable la confirme.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
