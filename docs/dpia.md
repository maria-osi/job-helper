<!-- setup-compliance sha256=6ff3fca654547b2a5330cd2bbc8a691369caa1cbb22b1e8504a1c7563778d210 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-04. Actualizado: 2026-12-09 (issue #42).

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** la persona usuaria y las personas reclutadoras cuyo nombre y cargo aparecen en las ofertas públicas de LinkedIn o puedan aparecer en las descripciones del Excel. No hay menores de 14 años.
- **Categorías especiales:** no.
- **Estado de la DPIA:** pendiente. Este documento es la primera versión y debe revisarla la persona responsable; la revisión deberá incluir el juicio de cobertura de habilidades (issues #28 y #32), el cambio de proveedor a Groq con embeddings locales (issue #36) y la fuente Excel con la publicación en Notion (issue #42).

Fuente: docs/CONSTITUTION.md, sección «Datos personales»

## 1. Descripción del tratamiento y sus fines

- **Datos de la persona usuaria:** el perfil (`profile.md`, texto libre sobre su experiencia y su stack) y los criterios de búsqueda (`criteria.yaml`). Los escribe ella, en local.
- **Datos de las ofertas:** título, empresa, ubicación, modalidad, salario publicado, URL y descripción, más las señales de confianza y el tamaño de la empresa. El catálogo local (`data/offer-catalog.sqlite`, issue #16) guarda de cada oferta puntuada ID, título, empresa, URL, modalidad, salario, descripción, subpuntuaciones, total, las habilidades de la oferta con su cobertura (completa, parcial o nada) y fecha de visto, sin `hiring_contact`. No son datos personales de personas físicas, salvo lo que la descripción pueda contener.
- **Datos del Excel (issue #42):** `Ofertas_AI.xlsx`, que deja otro agente en local (ruta en `OFFERS_XLSX_PATH`). El lector toma de él título, empresa, ubicación, modalidad, funciones, herramientas, experiencia, estado de la oferta, «Fuente y comprobación», el enlace y, de la hoja `Descripciones`, la descripción detallada, los requisitos y barreras y las condiciones. Son redacción propia del otro agente, no el anuncio original, y pueden nombrar a personas reclutadoras. El lector no abre el fichero de bloqueo `~$…`, no escribe en el libro y no lee los puntos del otro agente. Las ofertas puntuadas se guardan en el catálogo local como las de LinkedIn, con su descripción.
- **Datos de personas reclutadoras:** nombre y cargo del bloque «equipo de contratación» de la oferta (`hiring_contact`, issue #12). Solo viven en memoria durante la ejecución: no se escriben en disco, ni en logs, ni en errores, y no se envían a ningún servicio.
- **Datos de la ejecución:** el estado de cada oferta (visto, rechazado, aplicado) con su fecha, el log de ejecuciones y, en caso de bloqueo, el fichero de bloqueo. El log guarda URLs sin consulta ni fragmento y con la ruta reducida por lista blanca.
- **Datos del chat:** la pregunta que escribe la persona en `notebooks/offer_chat.ipynb`. No se guarda: solo viaja a Groq y no se escribe en disco ni en logs.
- **Fin:** producir cada día una lista de hasta cinco ofertas de LinkedIn que encajan con el perfil, sin repetir las ya vistas; publicar en Notion todas las ofertas nuevas del Excel que superan `fit_threshold`, y responder preguntas de la persona sobre las ofertas guardadas.
- **Sistemas:** Chrome local con un perfil dedicado; ficheros en `data/`; SQLite local para el estado; Qdrant local en `127.0.0.1:6334` con datos en `data/mem0-qdrant` y Mem0 para la memoria semántica (issue #13); Ollama local con `qwen3-embedding:0.6b` para los embeddings (issue #36); la API de Groq, externa, para el juicio de cobertura de habilidades y el chat de ofertas (issues #16 y #36).
- **Qué sale de la máquina para el juicio de cobertura:** hacia Groq, el título y la descripción de cada oferta nueva y el texto de «Dominado» y «En aprendizaje» del perfil (sin «Qué busco» ni el resto), para juzgar la cobertura de las habilidades que exige (issues #28 y #32). El juicio se guarda solo en el catálogo local y `stack_fit` se calcula en local, de forma determinista, a partir de él. Mem0 se llama sin inferencia y no extrae hechos.
- **Qué sale de la máquina en la publicación del Excel (issue #42):** hacia Groq, el título, el texto de la descripción de cada oferta nueva del Excel (descripción detallada, requisitos y barreras, condiciones, herramientas y experiencia requerida o, sin fila de descripción, herramientas, experiencia y funciones principales) y el texto de «Dominado» y «En aprendizaje» del perfil. Hacia Notion, directamente por su API y solo desde el adaptador de Notion, por cada oferta publicada: título, empresa, ubicación, modalidad, URL, puntuación total, las seis subpuntuaciones, fuente (LinkedIn o Web), posición, estado, señales de confianza y una nota («Por verificar», «sin descripción detallada»). A Notion no van la descripción, el perfil ni el contacto, y la publicación no pasa por Anthropic. El token (`NOTION_API_TOKEN`) solo viaja en la cabecera `Authorization` a la URL fija de Notion. La ejecución diaria la lanza `launchd` y escribe en `data/publish-offers.out.log` y `data/publish-offers.err.log` recuentos y, si falla, un mensaje fijo; los errores de lectura de `criteria.yaml` y `profile.md` nombran la ruta de esos ficheros, no datos de ofertas; un error no capturado fuera de `publish_offers` (por ejemplo de `uv`) iría con su traza a `data/publish-offers.err.log`, que puede incluir rutas pero no el token ni datos de oferta.
- **Qué sale de la máquina en el chat:** hacia Groq, la pregunta y la fecha de hoy para interpretar; para redactar, la pregunta y, por cada oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, más los hechos del resumen. El chat no envía descripciones, URL, `hiring_contact` ni el perfil.
- **Embeddings:** el texto del perfil y el título y la descripción de cada oferta guardada se convierten en vectores en Ollama local y no salen del ordenador. La memoria guarda además ID, empresa, URL, total y `saved_at` de cada oferta puntuada. Si existe la colección anterior `job_helper`, conserva lo que se guardó en ella con la API de embeddings anterior.
- **Encargados y transferencia:** Groq y Notion tratan los datos como encargados y necesitan cada uno su contrato (DP-10, RGPD 28.3; LOPDGDD 28). Anthropic no trata datos de oferta en esta tarea. Groq: el envío es una transferencia fuera del EEE (RGPD 44 a 46): Groq declara almacenar en Estados Unidos. Contrato, subencargados, conservación, entrenamiento y garantías de la transferencia están pendientes de que la persona responsable los verifique antes de usar datos reales. Notion: el envío de los datos de oferta a su API también puede ser una transferencia fuera del EEE (RGPD 44 a 46); su contrato y su ubicación están pendientes de verificar de la misma forma. Pendientes de la persona, que el código y los agentes no comprueban: (1) revisar el DPA de Groq y el de Notion para el plan en uso; (2) comprobar en la lista oficial del EU-US Data Privacy Framework (Decisión (UE) 2023/1795) si Groq y Notion están certificados; (3) si alguno no lo está, exigir cláusulas tipo (RGPD 46.2.c) en su DPA. Las excepciones del RGPD 49 no son un cauce habitual.

Fuente: README.md; docs/CONSTITUTION.md; entrevista (2026-12-04), issues #11 a #14 y #36

## 2. Necesidad y proporcionalidad

- **Base jurídica propuesta:** interés legítimo de la persona usuaria en su búsqueda de empleo (RGPD 6.1.f) para el nombre y el cargo de las personas reclutadoras. La ponderación por escrito está en la sección «Datos personales» de `docs/CONSTITUTION.md`: finalidad legítima, tratamiento necesario y mínimo y datos marginales y de contexto profesional. No se asume la exención de actividad exclusivamente personal o doméstica (RGPD 2.2.c). La persona responsable considera la búsqueda de empleo una actividad personal y no profesional y es decisión suya: los textos no resuelven si lo es y el TJUE interpreta la excepción de forma estricta (considerando 18). El considerando 18 dice que el Reglamento se aplica a los responsables o encargados que proporcionen los medios para actividades personales o domésticas. Que alcance a Groq depende además del ámbito territorial (RGPD 3), pendiente de que la persona responsable lo verifique.
- **Minimización:** se recogen solo los campos de la tarjeta y del detalle que el fin necesita. `hiring_contact` no se manda a ningún modelo ni se guarda. En el chat solo van los campos mínimos para interpretar y redactar (RGPD 25); la descripción y la URL no salen por esa vía. Las URLs del log van sin consulta ni fragmento y solo conservan `/jobs/search/` y `/jobs/view/<id>` numérico. El log y el fichero de bloqueo no llevan cookies, valores de `.env`, datos del perfil de Chrome ni contenido de páginas.
- **Limitación de la finalidad:** los datos sirven solo para la lista diaria, para el chat de ofertas y para la publicación en Notion de las ofertas del Excel. Para el modelo solo se envían a Groq, y solo los campos del apartado 1. La publicación en Notion (issue #42) combina el Excel con los datos de LinkedIn ya guardados (el estado y el catálogo comparten identidad) y envía solo los campos del apartado 1 a ese tercero.
- **Conservación (issue #13):** las descripciones de las ofertas y sus vectores se usan 30 días desde `saved_at`. Después quedan bloqueadas durante 5 años y se suprimen con el borrado manual (`build_purge_old_offers_service`). La colección anterior `job_helper` sigue los mismos plazos: el borrado manual suprime también sus ofertas vencidas y guardar el perfil retira la copia del perfil que quede en ella (issue #36). El catálogo de ofertas (issue #16) sigue los mismos plazos y el mismo borrado: pasados 30 días desde la fecha de visto, la oferta no se busca ni se muestra. Ambos plazos son constantes de la aplicación. El estado de las ofertas, el log y el fichero de bloqueo se conservan en `data/` hasta que la persona los borra a mano. No hay borrado automático.
- **Información a las personas reclutadoras:** no reciben información individual. Se aplica la exención por esfuerzo desproporcionado (RGPD 14.5.b), con un aviso publicado en el README sobre responsable, finalidad, plazos, borrado y derechos; el aviso dice que la descripción va a Groq, fuera del EEE, para el juicio de cobertura de sus habilidades, que su embedding se calcula en local y que el chat no la envía.

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-04), issues #11 a #13

> **Hueco:** la ponderación del interés legítimo está escrita en la Constitución, pero la persona responsable no la ha revisado frente al considerando 47 del RGPD ni ha confirmado que la exención doméstica (RGPD 2.2.c) no aplica a la búsqueda de empleo.
> **Hueco:** el plazo de 5 años de bloqueo es una decisión de la issue #13, tomada como criterio general de prescripción. No consta como plazo legal verificado.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| El stack del perfil y las descripciones se envían a Groq y a sus subencargados, sin contrato de encargo verificado | Media | Media | DP-10, RGPD 28; LOPDGDD 28 |
| La pregunta, los datos de las ofertas mostradas, el stack y las descripciones salen del EEE hacia Groq sin garantías de transferencia verificadas | Media | Media | DP-10, RGPD 28, 44 a 46 |
| Los datos de oferta y las descripciones del Excel salen hacia Notion (datos de oferta) y Groq (descripciones) sin contrato de encargo ni garantías de transferencia verificados | Media | Media | DP-10, RGPD 28, 44 a 46; LOPDGDD 28 |
| El token de Notion se filtra en un log, un error, el plist o la salida del comando | Baja | Alta | DP-11, RGPD 32 |
| Las filas de Notion se acumulan sin plazo (sin tope por ejecución ni borrado automático) | Media | Baja | DP-01, RGPD 5.1.e; DP-07, RGPD 17 |
| La pregunta del chat contiene datos personales de terceros (por ejemplo, el nombre de una persona reclutadora) | Baja | Media | DP-09, RGPD 5.1.c, 25 |
| Los datos se conservan más tiempo del necesario en Qdrant, en el historial de Mem0, en el catálogo o en `data/` | Media | Media | DP-01, RGPD 5.1.e |
| Las personas reclutadoras no saben que se lee su nombre y cargo | Media | Baja | DP-06, RGPD 14 |
| Un log, un error o una traza expone la clave de la API, el perfil, una descripción o la cookie de sesión | Baja | Alta | DP-11, RGPD 32; LOPDGDD 5 |
| Otro proceso o persona con acceso al ordenador lee `data/`, `.env` o el perfil de Chrome | Baja | Alta | DP-11, RGPD 32 |
| Un borrado no llega a todas las copias (vectores, historial, catálogo, estado, logs) | Baja | Media | DP-07, RGPD 17; DP-13, LOPDGDD 32 |
| Un incidente (CAPTCHA, cierre de sesión, fallo) no deja rastro para revisarlo | Baja | Baja | DP-12, RGPD 33 |
| La memoria combina el perfil con las ofertas evaluadas | Media | Baja | DP-14, RGPD 35 |

DP-08 (decisiones automatizadas y perfilado) no aplica: el sistema puntúa ofertas, no personas, y no toma decisiones sobre nadie. DP-02 queda cubierto por la base jurídica del apartado 2. DP-03, DP-04 y DP-05 no aplican: no hay consentimiento, menores ni categorías especiales.

Fuente: .claude/skills/data-protection-guideline/assets/checklist.md; entrevista (2026-12-04)

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Envío a Groq (chat) | Enviar solo la pregunta, la fecha, los campos mínimos de las ofertas mostradas y los hechos del resumen (calculados sobre todas las coincidencias); no enviar descripciones, URL, `hiring_contact` ni perfil; la clave y el modelo solo en `.env`; URL de la API fija | Implementado en las issues #16 y #36: los puertos del chat solo reciben esos campos, la configuración rechaza clave o modelo vacíos y la URL no se lee del entorno. Condiciones de Groq: pendientes de verificar |
| Datos de terceros en la pregunta | Aviso en el notebook junto a la celda de la pregunta; uso previsto: tecnologías y periodos | Implementado en la issue #16 como texto del notebook. El código no analiza la pregunta |
| Envío a Groq (juicio de cobertura) | Enviar solo el texto de «Dominado» y «En aprendizaje» y el título y la descripción de cada oferta nueva; no enviar `hiring_contact`; confirmar el contrato de encargo (RGPD 28.3), los subencargados, la conservación, el entrenamiento y las garantías de transferencia (RGPD 44 a 46) antes de usar datos reales | Implementado en las issues #28, #32 y #36. Contrato y garantías: pendientes de verificar por la persona responsable |
| Textos para embeddings | Calcularlos en local con Ollama, sin proxy ni redirecciones y sin la clave de Groq; desactivar la telemetría de Mem0 | Implementado en la issue #36: la configuración rechaza una URL de Ollama que no sea de loopback. El tipo de la memoria no declara `hiring_contact` (issue #13) |
| Conservación excesiva | Uso de 30 días, bloqueo de 5 años y borrado manual con función pública; fecha `saved_at` en cada oferta guardada y en el catálogo | Implementado en la issue #13: `saved_at` en cada oferta guardada y `build_purge_old_offers_service`, que nadie ejecuta de forma automática. En la issue #16 el borrado también suprime las ofertas del catálogo con el mismo criterio |
| Falta de información | Aviso en el README con responsable, finalidad, plazos, borrado manual y que `hiring_contact` no sale de la máquina | Aviso sobre `hiring_contact` (responsable, finalidad, base, conservación y derechos) publicado en el README en la issue #12. Plazos y borrado manual, publicados en el README en la issue #13. La sección «Chat de ofertas» del README (issue #16) dice cómo funciona, cómo configurarlo y qué datos recibe el modelo. Desde la issue #36 el README nombra a Groq como destino de la descripción y del stack, la transferencia y las condiciones pendientes (RGPD 14) |
| Exposición en logs y errores | Errores con mensaje sin valores, rutas ni cookies y con la causa técnica en `__cause__` cuando la hay en las issues #11 a #13 (los errores de #42 no la encadenan); log sin cookies ni contenido; URLs saneadas | Implementado en la issue #11 para el log, el bloqueo y los errores de la sesión de Chrome: las URLs van sin consulta ni fragmento y solo se conservan completas `/jobs/search/` y `/jobs/view/<id>` numérico; el resto de rutas se reduce a su primer segmento, así que no queda el alias de ningún perfil ni de otra página. En la issue #12, `hiring_contact` solo vive en memoria. En la issue #13, los errores de memoria y de configuración nombran la variable o el campo, nunca su valor, y se relanzan sin la causa encadenada para que la traza no muestre la clave ni los textos |
| Acceso local | `.env`, `profile.md`, `criteria.yaml`, `data/` y `.job-helper/` fuera de git; Qdrant y el puerto de Chrome solo en 127.0.0.1 | Implementado en la issue #11: `.gitignore` excluye los ficheros y carpetas locales, el perfil de Chrome es dedicado y el puerto de depuración solo escucha en 127.0.0.1 mientras corre la sesión. Ollama se llama solo por loopback (issue #36). Qdrant de la memoria escucha en `127.0.0.1:6334`, con datos en `data/mem0-qdrant`, y la configuración rechaza otro host (issue #13); el servidor debe arrancarse con ese volumen |
| Borrado incompleto | El borrado manual llega al vector de Qdrant, al historial de Mem0 y al catálogo; no hay copias de seguridad | Implementado en la issue #13: el borrado elimina el vector de Qdrant y las filas del historial de Mem0 de la oferta; repetirlo es seguro. En la issue #16 elimina también las filas del catálogo, y desde la #36 también los puntos de la colección anterior. El estado, el log y el bloqueo no se borran solos |
| Incidentes sin rastro | El freno deja bloqueo y log con la señal y la fecha | Implementado en la issue #11: `RunBrake` escribe `data/run-block` y `data/runs.jsonl`. `LinkedInOfferSource` lo consulta en cada página (issue #12); `build_daily_shortlist` lo crea en cada ejecución y su log recoge cada ejecución de la lista. Lo lanza el notebook `daily_shortlist.ipynb` |
| Envío a Notion | Enviar solo título, empresa, ubicación, modalidad, URL, puntuaciones, fuente, posición, estado, señales y nota; no enviar descripción, perfil ni contacto; URL de la API fija, sin seguir redirecciones; destino y token solo en `.env`; dar a la integración solo las capacidades de leer e insertar contenido; solo `GET` del esquema y `POST` de consulta y de creación | Implementado en la issue #42. Contrato (DPA), garantías de transferencia y certificación en el Data Privacy Framework: pendientes de la persona responsable |
| Token de Notion y logs de `launchd` | `NOTION_API_TOKEN` solo en `.env`; ni el plist, ni los errores ni la salida lo llevan; los errores técnicos tienen mensaje fijo (con un `reason` o un nombre de variable fijos en tres de ellos) y no encadenan la causa; los logs de `data/` llevan recuentos y, si falla, un mensaje fijo; los errores de lectura de `criteria.yaml` y `profile.md` nombran la ruta de esos ficheros, no datos de ofertas; un error no capturado fuera de `publish_offers` (por ejemplo de `uv`) iría con su traza a `data/publish-offers.err.log`, que puede incluir rutas pero no el token ni datos de oferta | Implementado en la issue #42 |
| Acumulación de filas en Notion | La persona las borra a mano; ningún código borra filas de Notion | Implementado en la issue #42: sin plazo automático. Sin tope por ejecución, las filas crecen hasta que la persona las borra |
| Combinación de fuentes | Esta DPIA y el hecho de que la memoria solo se escribe, nunca se lee para decidir | Esta evaluación; la shortlist solo escribe la memoria de ofertas y no la lee (issue #13) |

Fuente: entrevista (2026-12-04), issues #11 a #13, #16 y #36

> **Hueco:** el cifrado del disco de la máquina no consta en el proyecto. Queda fuera de lo que el código puede garantizar.

## Registro local de trazas

- **Monitoreo local de trazas:** ninguno declarado.
- **Dónde se guardan:** no aplica.
- **Retención documentada:** no aplica.
- **Ámbito y acceso:** no aplica.

Fuente: detect de setup-compliance, sin señales de traceMonitoring (2026-12-04)

> **Hueco:** no hay monitoreo local de trazas. Si se activa, hay que describir qué trazas se guardan, dónde, cuánto tiempo y quién accede.

## Revisión

La revisa la persona responsable. Hay que repetirla si se persiste `hiring_contact`, si cambia la API o el proveedor del modelo de lenguaje o de los embeddings, si se añade inferencia al uso de Mem0, si se envían más campos fuera de la máquina (a Groq o a Notion) (por ejemplo, descripciones en el chat, o «Qué busco» u otras secciones del perfil en el juicio de cobertura) o si el sistema lo usa otra persona. El cambio de proveedor de la issue #36 y la publicación en Notion de la issue #42 caen en este caso: la revisión está pendiente. Esta actualización no certifica cumplimiento.

Fuente: entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
