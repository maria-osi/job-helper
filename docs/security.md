<!-- setup-compliance sha256=8af6fc762ecc33721709e83e86885577af8e976b8ae41ad48d51af98c6c171d1 -->
# Threat model

Fecha: 2026-12-04. Actualizado: 2026-12-06 (issue #36).

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Sesión de LinkedIn (cookie `li_at` y perfil de Chrome dedicado) | `.job-helper/chrome-profile`, fuera de git | Da acceso a la cuenta de LinkedIn de la persona |
| `AI_API_KEY` y `GITHUB_TOKEN` | `.env`, fuera de git | Dan acceso a la API de Groq (juicio de cobertura y chat, con límites de uso o coste según la cuenta) y al repositorio |
| Perfil y criterios | `profile.md` y `criteria.yaml`, fuera de git | Son datos personales de la persona usuaria y salen en parte a la API |
| Estado de ofertas, memoria semántica, log de ejecuciones y fichero de bloqueo | `data/`, fuera de git | Guardan qué ofertas se vieron, el catálogo de ofertas (`offer-catalog.sqlite`), descripciones, vectores (también los de la colección anterior `job_helper`, si existe) y señales de riesgo |
| Cuenta de LinkedIn | LinkedIn | Un patrón de uso sospechoso puede limitarla o cerrarla |
| Nombre y cargo de personas reclutadoras | Memoria del proceso, solo durante la ejecución | Son datos de terceros |

Fuente: docs/CONSTITUTION.md; README.md; .gitignore; entrevista (2026-12-04), issues #11 a #13, #16 y #36

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Persona usuaria | Total, en su ordenador | Ver sus cinco ofertas diarias |
| LinkedIn | Ve las páginas que se cargan, la búsqueda que se teclea y su ritmo | Detectar automatización y proteger la plataforma |
| Groq y sus subencargados | Reciben el título y la descripción de las ofertas nuevas con el texto de «Dominado» y «En aprendizaje», sin «Qué busco» ni el resto del perfil (juicio de cobertura); y la pregunta del chat, la fecha, por oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, y los hechos del resumen (se calculan sobre todas las coincidencias) | Prestar el servicio del modelo de lenguaje |
| Autoras y autores de ofertas | Controlan el texto de las descripciones | Pueden incluir texto malicioso o engañoso |
| Otro proceso o persona con acceso a la máquina | Lectura de ficheros locales | Robar sesión, claves o datos |
| Dependencias de terceros | Se ejecutan en el proceso | Un paquete comprometido leería datos y claves |

Fuente: README.md; entrevista (2026-12-04), issues #11 a #13 y #16

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones: una descripción de oferta o la pregunta incluye texto que intenta dar órdenes a un modelo | Perfil, memoria, claves | La puntuación es determinista a partir del juicio guardado y trata el texto como datos. Mem0 se llama sin inferencia y no ejecuta instrucciones. El modelo de Groq recibe la descripción y el stack para juzgar la cobertura: su respuesta se valida como lista de habilidades con cobertura `full`, `partial` o `none` (un valor desconocido la invalida), se normaliza (máximo 30) y solo se usa para puntuar, sin ejecutarse. El chat no envía descripciones, perfil ni `hiring_contact`; el modelo no tiene herramientas ejecutables ni acceso a ficheros (se pide un objeto JSON que no se ejecuta); su salida es dato no fiable que solo se muestra, no se ejecuta ni se escribe en disco, y un ID que no corresponde a una oferta mostrada se descarta. El código valida la consulta que devuelve el modelo (periodo y términos) y no la corrige. Si se añaden herramientas o un agente, hay que repetir este análisis |
| T-02 | Fuga de datos por las respuestas o por el envío: el perfil, las descripciones o `hiring_contact` salen de la máquina hacia donde no deben o aparecen en errores | Perfil, descripciones, `hiring_contact`, `AI_API_KEY` | Para el modelo solo salen datos hacia Groq: título y descripción de las ofertas nuevas con el texto de «Dominado» y «En aprendizaje», sin «Qué busco» ni el resto del perfil, y, en el chat, la pregunta, la fecha, los campos mínimos de las ofertas mostradas y los hechos del resumen. Van por HTTPS a una URL fija en el código, sin seguir redirecciones y con tiempo máximo de espera. Los embeddings se calculan en Ollama local: la configuración exige una URL de loopback, el cliente ignora los proxies del entorno, no sigue redirecciones y no envía `AI_API_KEY`. `hiring_contact` no sale. La telemetría de Mem0 se desactiva. Los errores de memoria, de configuración, de catálogo y del modelo nombran la variable o dan un mensaje fijo, nunca el valor, la clave, la pregunta ni las respuestas, y se relanzan sin la causa encadenada; los logs no llevan valores. La pregunta puede contener datos de terceros que escriba la persona: el notebook lo avisa y el código no lo analiza |
| T-03 | Envenenamiento de datos: ofertas manipuladas alteran la memoria o la lista | Memoria semántica, lista diaria | La lista se puntúa con reglas fijas sobre perfil y criterios. La shortlist escribe la memoria de ofertas pero no la lee. Los filtros de exclusión descartan ofertas que incumplen los criterios |
| T-04 | LinkedIn detecta la automatización y limita o cierra la cuenta | Cuenta de LinkedIn | Solo lectura salvo las palabras de la búsqueda, que se escriben en el cuadro de búsqueda y se envían (sin clics, candidaturas, mensajes ni inicio de sesión), pausas con `HumanPacer` (también entre carácter y carácter al teclear), topes duros de 3 búsquedas, 30 ofertas y 3 perfiles, y un freno que para ante CAPTCHA, actividad inusual o cierre de sesión y bloquea hasta que la persona borre `data/run-block`. El freno (`RunBrake`), el bloqueo y el log por ejecución existen desde la issue #11; los topes duros, las pausas y la recolección (`LinkedInOfferSource`) existen desde la issue #12; el tecleo de la búsqueda, desde la issue #34. `notebooks/daily_shortlist.ipynb` lanza la ejecución diaria, que crea un freno por ejecución |
| T-05 | Robo de la sesión de LinkedIn o de las claves | Sesión, `.env` | Perfil de Chrome dedicado en `.job-helper/chrome-profile` y fuera de git. El puerto de depuración solo escucha en 127.0.0.1 y solo mientras corre la sesión (`ChromeSession`, issue #11). Ningún log, error ni traza lleva la cookie ni las claves, y el log conserva solo las rutas `/jobs/search/` y `/jobs/view/<id>` numérico y reduce cualquier otra a su primer segmento, así que no queda ningún alias |
| T-06 | Qdrant, Ollama o el puerto de Chrome quedan expuestos fuera del ordenador | Memoria, sesión | Qdrant y el puerto de Chrome escuchan solo en 127.0.0.1. El puerto de Chrome se cierra al terminar la sesión (existe desde la issue #11). El Qdrant de la memoria (`127.0.0.1:6334`, datos en `data/mem0-qdrant`) lo valida la configuración: rechaza un host que no sea 127.0.0.1 o localhost (issue #13). El servidor debe arrancarse con ese volumen y publicando el puerto solo en 127.0.0.1. Para Ollama la configuración rechaza una URL que no sea de loopback (issue #36); que el servidor no escuche fuera del ordenador depende de cómo se arranque |
| T-07 | Un paquete de terceros comprometido | Todos | Dependencias con versión mínima en `pyproject.toml` y lockfile de uv. Groq se llama con `urllib`, sin SDK |

Fuente: README.md; pyproject.toml; entrevista (2026-12-04), issues #11 a #13 y #16

> **Hueco:** T-07 no tiene una mitigación activa de revisión de dependencias (auditoría, fijado por hash). Queda como práctica por definir.

## Riesgo residual

- LinkedIn puede detectar la automatización: el proyecto no oculta que usa un navegador controlado, y las pausas solo evitan un ritmo de intervalos fijos.
- Las condiciones de Groq (contrato de encargo, subencargados, conservación, entrenamiento y garantías de la transferencia fuera del EEE; Groq declara almacenar en Estados Unidos) están pendientes de que la persona responsable las verifique antes de usar datos reales.
- El modelo puede dar una frase equivocada o inventada; el código fija qué ofertas salen y descarta frases de IDs no mostrados, pero no comprueba que el texto sea cierto.
- El cifrado del disco y el acceso físico a la máquina quedan fuera del proyecto.

Fuente: README.md, sección «Límites»; entrevista (2026-12-04)

> **Hueco:** la aceptación de estos riesgos residuales está pendiente de que la persona responsable la confirme.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
