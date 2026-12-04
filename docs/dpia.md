<!-- setup-compliance sha256=6ff3fca654547b2a5330cd2bbc8a691369caa1cbb22b1e8504a1c7563778d210 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-04.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** la persona usuaria y las personas reclutadoras cuyo nombre y cargo aparecen en ofertas públicas. No hay menores de 14 años.
- **Categorías especiales:** no.
- **Estado de la DPIA:** pendiente. Este documento es la primera versión y debe revisarla la persona responsable.

Fuente: docs/CONSTITUTION.md, sección «Datos personales»

## 1. Descripción del tratamiento y sus fines

- **Datos de la persona usuaria:** el perfil (`profile.md`, texto libre sobre su experiencia y su stack) y los criterios de búsqueda (`criteria.yaml`). Los escribe ella, en local.
- **Datos de las ofertas:** título, empresa, ubicación, URL y descripción, más las señales de confianza y el tamaño de la empresa. No son datos personales de personas físicas, salvo lo que la descripción pueda contener.
- **Datos de personas reclutadoras:** nombre y cargo del bloque «equipo de contratación» de la oferta (`hiring_contact`, issue #12). Solo viven en memoria durante la ejecución: no se escriben en disco, ni en logs, ni en errores, y no se envían a ningún servicio.
- **Datos de la ejecución:** el estado de cada oferta (visto, rechazado, aplicado) con su fecha, el log de ejecuciones y, en caso de bloqueo, el fichero de bloqueo. El log guarda URLs sin consulta ni fragmento y con la ruta reducida por lista blanca.
- **Fin:** producir cada día una lista de hasta cinco ofertas que encajan con el perfil, sin repetir las ya vistas.
- **Sistemas:** Chrome local; APIs públicas de InfoJobs, Greenhouse, Lever y Ashby; Notion para el resumen del top 5; ficheros en `data/`; SQLite, Qdrant, Mem0 y OpenCode siguen previstos en la issue #13.
- **Qué sale de la máquina hoy:** las consultas y credenciales de aplicación hacia InfoJobs; la identificación del tablero hacia cada ATS; y hacia Notion solo título, empresa, ubicación, modalidad, fuente, URL, posición, puntuaciones y señales de confianza.
- **Qué sale de la máquina (previsto en la issue #13):** solo el texto del perfil y el título y la descripción de cada oferta, hacia la API de OpenCode y sus subencargados (por ejemplo OpenAI).

Fuente: README.md; docs/CONSTITUTION.md; entrevista (2026-12-04), issues #11 a #14

> **Hueco:** la memoria semántica y la llamada a la API de OpenCode aún no existen en el código; este apartado describe el diseño previsto.

## 2. Necesidad y proporcionalidad

- **Base jurídica propuesta:** interés legítimo de la persona usuaria en su búsqueda de empleo (RGPD 6.1.f) para el nombre y el cargo de las personas reclutadoras. No se asume la exención de actividad exclusivamente personal o doméstica (RGPD 2.2.c).
- **Minimización:** se recogen solo los campos necesarios. `hiring_contact`, el perfil y las descripciones completas no se publican en Notion. Logs y errores no llevan cookies, secretos ni cuerpos de respuestas.
- **Limitación de la finalidad:** las fuentes se combinan únicamente para ordenar la lista diaria; Notion recibe solo su resumen final.
- **Conservación prevista (issue #13):** las descripciones de las ofertas y sus vectores se usan 30 días. Después quedan bloqueadas durante 5 años y se suprimen con el borrado manual. El estado de las ofertas, el log y el fichero de bloqueo se conservan en `data/` hasta que la persona los borra a mano. No hay borrado automático.
- **Información a las personas reclutadoras:** no reciben información individual. Se prevé la exención por esfuerzo desproporcionado (RGPD 14.5.b), con un aviso publicado en el README sobre responsable, finalidad, plazos y derechos.

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-04), issues #11 a #13

> **Hueco:** falta documentar el test de ponderación del interés legítimo (considerando 47 del RGPD) y confirmar que la exención doméstica (RGPD 2.2.c) no aplica a la búsqueda de empleo.
> **Hueco:** el plazo de 5 años de bloqueo es una decisión de la issue #13, tomada como criterio general de prescripción. No consta como plazo legal verificado.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| El perfil y las descripciones se envían a la API de OpenCode y a sus subencargados, sin contrato de encargo verificado | Media | Media | DP-10, RGPD 28; LOPDGDD 28 |
| Los datos se conservan más tiempo del necesario en Qdrant, en el historial de Mem0 o en `data/` | Media | Media | DP-01, RGPD 5.1.e |
| Las personas reclutadoras no saben que se lee su nombre y cargo | Media | Baja | DP-06, RGPD 14 |
| Un log, un error o una traza expone la clave de la API, el perfil, una descripción o la cookie de sesión | Baja | Alta | DP-11, RGPD 32; LOPDGDD 5 |
| Una integración externa recibe más datos de los necesarios o se configura con permisos excesivos | Media | Media | DP-01, DP-10; RGPD 5.1.c, 28, 32 |
| Otro proceso o persona con acceso al ordenador lee `data/`, `.env` o el perfil de Chrome | Baja | Alta | DP-11, RGPD 32 |
| Un borrado no llega a todas las copias (vectores, historial, estado, logs) | Baja | Media | DP-07, RGPD 17; DP-13, LOPDGDD 32 |
| Un incidente (CAPTCHA, cierre de sesión, fallo) no deja rastro para revisarlo | Baja | Baja | DP-12, RGPD 33 |
| La memoria combina el perfil con las ofertas evaluadas | Media | Baja | DP-14, RGPD 35 |

DP-08 (decisiones automatizadas y perfilado) no aplica: el sistema puntúa ofertas, no personas, y no toma decisiones sobre nadie. DP-02 queda cubierto por la base jurídica del apartado 2. DP-03, DP-04 y DP-05 no aplican: no hay consentimiento, menores ni categorías especiales.

Fuente: .claude/skills/data-protection-guideline/assets/checklist.md; entrevista (2026-12-04)

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Envío a la API de OpenCode | Enviar solo el perfil y el título y la descripción de cada oferta; no enviar `hiring_contact`; desactivar la telemetría de Mem0; confirmar el contrato de encargo (RGPD 28.3), los subencargados y las garantías de transferencia (RGPD 44 a 46) antes de usar datos reales | Previsto en la issue #13. Contrato pendiente de verificar |
| Conservación excesiva | Uso de 30 días, bloqueo de 5 años y borrado manual con función pública; fecha `saved_at` en cada oferta guardada | Previsto en la issue #13 |
| Falta de información | Aviso en el README con responsable, finalidad, plazos, borrado manual y que `hiring_contact` no sale de la máquina | Aviso sobre `hiring_contact` (responsable, finalidad, base, conservación y derechos) publicado en el README en la issue #12. Plazos y borrado manual, previstos en la issue #13 |
| Exposición en logs y errores | Errores con mensaje sin valores, rutas ni cookies y con la causa técnica en `__cause__` cuando la hay; log sin cookies ni contenido; URLs saneadas | Implementado en la issue #11 para el log, el bloqueo y los errores de la sesión de Chrome: las URLs van sin consulta ni fragmento y solo se conservan completas `/jobs/search/` y `/jobs/view/<id>` numérico; el resto de rutas se reduce a su primer segmento, así que no queda el alias de ningún perfil ni de otra página. En la issue #12, `hiring_contact` solo vive en memoria. Previsto en las issues #12 y #13 para el resto |
| Acceso local | `.env`, `profile.md`, `criteria.yaml`, `data/` y `.job-helper/` fuera de git; Qdrant y el puerto de Chrome solo en 127.0.0.1 | Implementado en la issue #11: `.gitignore` excluye los ficheros y carpetas locales, el perfil de Chrome es dedicado y el puerto de depuración solo escucha en 127.0.0.1 mientras corre la sesión. Qdrant en 127.0.0.1, previsto en la issue #13 |
| Fuentes externas y Notion | Credenciales solo en `.env`; `sources.yaml` fuera de git; APIs de ofertas en solo lectura; Notion recibe únicamente el resumen y hace upsert por clave | Implementado en la issue #19; falta configurar y compartir la integración personal antes de una ejecución real |
| Borrado incompleto | El borrado manual llega al vector de Qdrant y al historial de Mem0; no hay copias de seguridad | Previsto en la issue #13 |
| Incidentes sin rastro | El freno deja bloqueo y log con la señal y la fecha | Implementado en la issue #11: `RunBrake` escribe `data/run-block` y `data/runs.jsonl`. `LinkedInOfferSource` lo consulta en cada página (issue #12); ningún caso de uso diario lo cablea todavía |
| Combinación de fuentes | Esta DPIA y el hecho de que la memoria solo se escribe, nunca se lee para decidir | Esta evaluación; el resto, previsto |

Fuente: entrevista (2026-12-04), issues #11 a #13

> **Hueco:** el cifrado del disco de la máquina no consta en el proyecto. Queda fuera de lo que el código puede garantizar.

## Registro local de trazas

- **Monitoreo local de trazas:** ninguno declarado.
- **Dónde se guardan:** no aplica.
- **Retención documentada:** no aplica.
- **Ámbito y acceso:** no aplica.

Fuente: detect de setup-compliance, sin señales de traceMonitoring (2026-12-04)

> **Hueco:** no hay monitoreo local de trazas. Si se activa, hay que describir qué trazas se guardan, dónde, cuánto tiempo y quién accede.

## Revisión

La revisa la persona responsable. Hay que repetirla si se persiste `hiring_contact`, cambia una API o proveedor, se añade inferencia, se envían más campos a Notion o fuera de la máquina, o si el sistema lo usa otra persona.

Fuente: entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
