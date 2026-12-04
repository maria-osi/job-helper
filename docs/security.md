<!-- setup-compliance sha256=8af6fc762ecc33721709e83e86885577af8e976b8ae41ad48d51af98c6c171d1 -->
# Threat model

Fecha: 2026-12-04.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Sesión de LinkedIn (cookie `li_at` y perfil de Chrome dedicado) | `.job-helper/chrome-profile`, fuera de git | Da acceso a la cuenta de LinkedIn de la persona |
| Tokens de OpenCode, GitHub, InfoJobs y Notion | `.env`, fuera de git | Dan acceso a servicios externos y al repositorio |
| Perfil, criterios y fuentes | `profile.md`, `criteria.yaml` y `sources.yaml`, fuera de git | Incluyen preferencias personales y configuración de integraciones |
| Estado de ofertas, memoria semántica, log de ejecuciones y fichero de bloqueo | `data/`, fuera de git | Guardan qué ofertas se vieron, descripciones, vectores y señales de riesgo |
| Cuenta de LinkedIn | LinkedIn | Un patrón de uso sospechoso puede limitarla o cerrarla |
| Nombre y cargo de personas reclutadoras | Memoria del proceso, solo durante la ejecución | Son datos de terceros |

Fuente: docs/CONSTITUTION.md; README.md; .gitignore; entrevista (2026-12-04), issues #11 a #13

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Persona usuaria | Total, en su ordenador | Ver sus cinco ofertas diarias |
| LinkedIn | Ve las páginas que se cargan y su ritmo | Detectar automatización y proteger la plataforma |
| API de OpenCode y sus subencargados (por ejemplo OpenAI) | Reciben el perfil y las descripciones de ofertas | Prestar el servicio de embeddings |
| InfoJobs y ATS públicos | Reciben consultas o el identificador de un tablero; devuelven ofertas públicas | Proveer vacantes en solo lectura |
| Notion | Recibe el resumen puntuado del top 5, sin perfil, descripción ni recruiter | Mostrar la lista diaria |
| Autoras y autores de ofertas | Controlan el texto de las descripciones | Pueden incluir texto malicioso o engañoso |
| Otro proceso o persona con acceso a la máquina | Lectura de ficheros locales | Robar sesión, claves o datos |
| Dependencias de terceros | Se ejecutan en el proceso | Un paquete comprometido leería datos y claves |

Fuente: README.md; entrevista (2026-12-04), issues #11 a #13

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones: una descripción de oferta incluye texto que intenta dar órdenes a un modelo | Perfil, memoria, claves | La puntuación es determinista y trata el texto como datos. Mem0 se llama sin inferencia y no ejecuta instrucciones. Ningún modelo actúa sobre las ofertas ni sobre LinkedIn. Si se añade inferencia o un agente, hay que repetir este análisis |
| T-02 | Fuga de datos por respuestas o integraciones: perfil, descripciones, `hiring_contact` o secretos salen de la máquina | Perfil, ofertas, `hiring_contact`, claves | Notion recibe solo el resumen puntuado; `hiring_contact` y descripciones no salen por esa vía. Los errores HTTP no incluyen URL, cuerpo ni credenciales. OpenCode sigue previsto y separado |
| T-03 | Envenenamiento de datos: ofertas manipuladas alteran la memoria o la lista | Memoria semántica, lista diaria | La lista se puntúa con reglas fijas sobre perfil y criterios. La shortlist escribe la memoria de ofertas pero no la lee. Los filtros de exclusión descartan ofertas que incumplen los criterios |
| T-04 | LinkedIn detecta la automatización y limita o cierra la cuenta | Cuenta de LinkedIn | Solo lectura, pausas con `HumanPacer`, topes duros de 3 búsquedas, 30 ofertas y 3 perfiles, y un freno que para ante CAPTCHA, actividad inusual o cierre de sesión y bloquea hasta que la persona borre `data/run-block`. El freno (`RunBrake`), el bloqueo y el log por ejecución existen desde la issue #11; los topes duros, las pausas y la recolección de solo lectura (`LinkedInOfferSource`) existen desde la issue #12 |
| T-05 | Robo de la sesión de LinkedIn o de las claves | Sesión, `.env` | Perfil de Chrome dedicado en `.job-helper/chrome-profile` y fuera de git. El puerto de depuración solo escucha en 127.0.0.1 y solo mientras corre la sesión (`ChromeSession`, issue #11). Ningún log, error ni traza lleva la cookie ni las claves, y el log conserva solo las rutas `/jobs/search/` y `/jobs/view/<id>` numérico y reduce cualquier otra a su primer segmento, así que no queda ningún alias |
| T-06 | Qdrant o el puerto de Chrome quedan expuestos fuera del ordenador | Memoria, sesión | Ambos escuchan solo en 127.0.0.1. El puerto de Chrome se cierra al terminar la sesión (existe desde la issue #11). Qdrant está previsto en la issue #13 |
| T-07 | Un portal devuelve JSON manipulado, excesivo o incompatible | Lista diaria, disponibilidad | Conversión a un modelo común, validación de forma, límites de volumen, filtros antes/después del detalle y tests sin red con datos ficticios |
| T-07 | Un paquete de terceros comprometido | Todos | Dependencias con versión mínima en `pyproject.toml` y lockfile de uv |

Fuente: README.md; pyproject.toml; entrevista (2026-12-04), issues #11 a #13

> **Hueco:** T-07 no tiene una mitigación activa de revisión de dependencias (auditoría, fijado por hash). Queda como práctica por definir.
> **Hueco:** T-04 y T-05 dependen en parte de la ejecución diaria: `LinkedInOfferSource` usa el freno y la sesión, pero ningún caso de uso la cablea todavía.

## Riesgo residual

- LinkedIn puede detectar la automatización: el proyecto no oculta que usa un navegador controlado, y las pausas solo evitan un ritmo de intervalos fijos.
- El contrato de encargo con la API de OpenCode, sus subencargados y las transferencias internacionales están pendientes de verificar.
- El cifrado del disco y el acceso físico a la máquina quedan fuera del proyecto.
- La persona responsable acepta estos riesgos.

Fuente: README.md, sección «Límites»; entrevista (2026-12-04)

> **Hueco:** falta confirmar con la persona responsable que acepta estos riesgos residuales.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
