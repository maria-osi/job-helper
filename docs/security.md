<!-- setup-compliance sha256=8af6fc762ecc33721709e83e86885577af8e976b8ae41ad48d51af98c6c171d1 -->
# Threat model

Fecha: 2026-12-04.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Sesión de LinkedIn (cookie `li_at` y perfil de Chrome dedicado) | `.job-helper/chrome-profile`, fuera de git | Da acceso a la cuenta de LinkedIn de la persona |
| `AI_API_KEY`, `ANTHROPIC_API_KEY` y `GITHUB_TOKEN` | `.env`, fuera de git | Dan acceso a la API de IA (embeddings y juicio de cobertura de habilidades), a la API de Claude (con coste) y al repositorio |
| Perfil y criterios | `profile.md` y `criteria.yaml`, fuera de git | Son datos personales de la persona usuaria y salen en parte a la API |
| Estado de ofertas, memoria semántica, log de ejecuciones y fichero de bloqueo | `data/`, fuera de git | Guardan qué ofertas se vieron, el catálogo de ofertas (`offer-catalog.sqlite`), descripciones, vectores y señales de riesgo |
| Cuenta de LinkedIn | LinkedIn | Un patrón de uso sospechoso puede limitarla o cerrarla |
| Nombre y cargo de personas reclutadoras | Memoria del proceso, solo durante la ejecución | Son datos de terceros |

Fuente: docs/CONSTITUTION.md; README.md; .gitignore; entrevista (2026-12-04), issues #11 a #13 y #16

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Persona usuaria | Total, en su ordenador | Ver sus cinco ofertas diarias |
| LinkedIn | Ve las páginas que se cargan, la búsqueda que se teclea y su ritmo | Detectar automatización y proteger la plataforma |
| API de IA configurada y sus subencargados (por ejemplo OpenAI) | Reciben el perfil y las descripciones de ofertas guardadas (embeddings) y el título y la descripción de las ofertas nuevas con el texto de «Dominado» y «En aprendizaje», sin «Qué busco» ni el resto del perfil (juicio de cobertura) | Prestar el servicio de embeddings y de juicio de cobertura |
| Anthropic (Claude) | Recibe la pregunta del chat, por oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, y los hechos del resumen (se calculan sobre todas las coincidencias) | Prestar el servicio del modelo del chat |
| Autoras y autores de ofertas | Controlan el texto de las descripciones | Pueden incluir texto malicioso o engañoso |
| Otro proceso o persona con acceso a la máquina | Lectura de ficheros locales | Robar sesión, claves o datos |
| Dependencias de terceros | Se ejecutan en el proceso | Un paquete comprometido leería datos y claves |

Fuente: README.md; entrevista (2026-12-04), issues #11 a #13 y #16

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones: una descripción de oferta o la pregunta incluye texto que intenta dar órdenes a un modelo | Perfil, memoria, claves | La puntuación es determinista a partir del juicio guardado y trata el texto como datos. Mem0 se llama sin inferencia y no ejecuta instrucciones. La API de IA recibe la descripción y el stack para juzgar la cobertura: su respuesta se valida como lista de habilidades con cobertura `full`, `partial` o `none` (un valor desconocido la invalida), se normaliza (máximo 30) y solo se usa para puntuar, sin ejecutarse. Claude (chat) no recibe descripciones, ni perfil, ni `hiring_contact`; no tiene herramientas ejecutables ni acceso a ficheros (la salida estructurada se pide con un esquema que no se ejecuta); su salida es dato no fiable que solo se muestra, no se ejecuta ni se escribe en disco, y un ID que no corresponde a una oferta mostrada se descarta. El código valida la consulta que devuelve Claude (periodo y términos) y no la corrige. Si se añaden herramientas o un agente, hay que repetir este análisis |
| T-02 | Fuga de datos por las respuestas: el perfil, las descripciones o `hiring_contact` salen de la máquina o aparecen en errores | Perfil, descripciones, `hiring_contact` | A la API de IA solo van el perfil y el título y la descripción de las ofertas guardadas (embeddings) y el título y la descripción de las ofertas nuevas con el texto de «Dominado» y «En aprendizaje», sin «Qué busco» ni el resto del perfil (juicio de cobertura). A Anthropic solo van la pregunta, los campos mínimos de las ofertas mostradas y los hechos del resumen (calculados sobre todas las coincidencias), por HTTPS con el SDK oficial y la URL oficial fija (no hereda `ANTHROPIC_BASE_URL`), con tiempo máximo de espera. `hiring_contact` no sale. La telemetría de Mem0 se desactiva. Los errores de memoria, de configuración, de catálogo y del modelo nombran la variable o dan un mensaje fijo, nunca el valor, la clave, la pregunta ni las respuestas, y se relanzan sin la causa encadenada; los logs no llevan valores. La pregunta puede contener datos de terceros que escriba la persona: el notebook lo avisa y el código no lo analiza |
| T-03 | Envenenamiento de datos: ofertas manipuladas alteran la memoria o la lista | Memoria semántica, lista diaria | La lista se puntúa con reglas fijas sobre perfil y criterios. La shortlist escribe la memoria de ofertas pero no la lee. Los filtros de exclusión descartan ofertas que incumplen los criterios |
| T-04 | LinkedIn detecta la automatización y limita o cierra la cuenta | Cuenta de LinkedIn | Solo lectura salvo las palabras de la búsqueda, que se escriben en el cuadro de búsqueda y se envían (sin clics, candidaturas, mensajes ni inicio de sesión), pausas con `HumanPacer` (también entre carácter y carácter al teclear), topes duros de 3 búsquedas, 30 ofertas y 3 perfiles, y un freno que para ante CAPTCHA, actividad inusual o cierre de sesión y bloquea hasta que la persona borre `data/run-block`. El freno (`RunBrake`), el bloqueo y el log por ejecución existen desde la issue #11; los topes duros, las pausas y la recolección (`LinkedInOfferSource`) existen desde la issue #12; el tecleo de la búsqueda, desde la issue #34 |
| T-05 | Robo de la sesión de LinkedIn o de las claves | Sesión, `.env` | Perfil de Chrome dedicado en `.job-helper/chrome-profile` y fuera de git. El puerto de depuración solo escucha en 127.0.0.1 y solo mientras corre la sesión (`ChromeSession`, issue #11). Ningún log, error ni traza lleva la cookie ni las claves, y el log conserva solo las rutas `/jobs/search/` y `/jobs/view/<id>` numérico y reduce cualquier otra a su primer segmento, así que no queda ningún alias |
| T-06 | Qdrant o el puerto de Chrome quedan expuestos fuera del ordenador | Memoria, sesión | Ambos escuchan solo en 127.0.0.1. El puerto de Chrome se cierra al terminar la sesión (existe desde la issue #11). El Qdrant de la memoria (`127.0.0.1:6334`, datos en `data/mem0-qdrant`) lo valida la configuración: rechaza un host que no sea 127.0.0.1 o localhost (issue #13). El servidor debe arrancarse con ese volumen y publicando el puerto solo en 127.0.0.1 |
| T-07 | Un paquete de terceros comprometido | Todos | Dependencias con versión mínima en `pyproject.toml` (entre ellas `anthropic>=2.17.0`, el SDK oficial) y lockfile de uv. El contrato «Anthropic solo en ai» limita el SDK a `infrastructure/ai` |

Fuente: README.md; pyproject.toml; entrevista (2026-12-04), issues #11 a #13 y #16

> **Hueco:** T-07 no tiene una mitigación activa de revisión de dependencias (auditoría, fijado por hash). Queda como práctica por definir.
> **Hueco:** T-04 y T-05 dependen en parte de la ejecución diaria: `build_daily_shortlist` ya crea el freno por ejecución y `LinkedInOfferSource` lo usa con la sesión. Falta que un comando lance el caso de uso.

## Riesgo residual

- LinkedIn puede detectar la automatización: el proyecto no oculta que usa un navegador controlado, y las pausas solo evitan un ritmo de intervalos fijos.
- El contrato de encargo con la API de IA configurada, sus subencargados y las transferencias internacionales están pendientes de verificar.
- Las condiciones de Anthropic para la cuenta de API (rol, contrato, conservación, entrenamiento y transferencia fuera del EEE): la persona responsable declara haberlas revisado. Es una verificación suya que este documento no comprueba.
- Claude puede dar una frase equivocada o inventada; el código fija qué ofertas salen y descarta frases de IDs no mostrados, pero no comprueba que el texto sea cierto.
- El cifrado del disco y el acceso físico a la máquina quedan fuera del proyecto.
- La persona responsable acepta estos riesgos.

Fuente: README.md, sección «Límites»; entrevista (2026-12-04)

> **Hueco:** falta confirmar con la persona responsable que acepta estos riesgos residuales.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
