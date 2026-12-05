<!-- setup-compliance sha256=6ff3fca654547b2a5330cd2bbc8a691369caa1cbb22b1e8504a1c7563778d210 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-04.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** la persona usuaria y las personas reclutadoras cuyo nombre y cargo aparecen en las ofertas públicas de LinkedIn. No hay menores de 14 años.
- **Categorías especiales:** no.
- **Estado de la DPIA:** pendiente. Este documento es la primera versión y debe revisarla la persona responsable; la revisión deberá incluir el juicio de cobertura de habilidades con la API de IA (issues #28 y #32).

Fuente: docs/CONSTITUTION.md, sección «Datos personales»

## 1. Descripción del tratamiento y sus fines

- **Datos de la persona usuaria:** el perfil (`profile.md`, texto libre sobre su experiencia y su stack) y los criterios de búsqueda (`criteria.yaml`). Los escribe ella, en local.
- **Datos de las ofertas:** título, empresa, ubicación, modalidad, salario publicado, URL y descripción, más las señales de confianza y el tamaño de la empresa. El catálogo local (`data/offer-catalog.sqlite`, issue #16) guarda de cada oferta puntuada ID, título, empresa, URL, modalidad, salario, descripción, subpuntuaciones, total, las habilidades de la oferta con su cobertura (completa, parcial o nada) y fecha de visto, sin `hiring_contact`. No son datos personales de personas físicas, salvo lo que la descripción pueda contener.
- **Datos de personas reclutadoras:** nombre y cargo del bloque «equipo de contratación» de la oferta (`hiring_contact`, issue #12). Solo viven en memoria durante la ejecución: no se escriben en disco, ni en logs, ni en errores, y no se envían a ningún servicio.
- **Datos de la ejecución:** el estado de cada oferta (visto, rechazado, aplicado) con su fecha, el log de ejecuciones y, en caso de bloqueo, el fichero de bloqueo. El log guarda URLs sin consulta ni fragmento y con la ruta reducida por lista blanca.
- **Datos del chat:** la pregunta que escribe la persona en `notebooks/offer_chat.ipynb`. No se guarda: solo viaja a Anthropic y no se escribe en disco ni en logs.
- **Fin:** producir cada día una lista de hasta cinco ofertas que encajan con el perfil, sin repetir las ya vistas, y responder preguntas de la persona sobre las ofertas guardadas.
- **Sistemas:** Chrome local con un perfil dedicado; ficheros en `data/`; SQLite local para el estado; Qdrant local en `127.0.0.1:6334` con datos en `data/mem0-qdrant` y Mem0 para la memoria semántica (issue #13); la API de IA configurada, externa, para los embeddings y el juicio de cobertura de habilidades; la API de Anthropic (Claude), externa, para el chat de ofertas (issue #16).
- **Qué sale de la máquina:** hacia la API de IA configurada y sus subencargados (por ejemplo OpenAI), el texto del perfil y el título y la descripción de cada oferta guardada, para calcular embeddings, y el título y la descripción de cada oferta nueva, junto con el texto de «Dominado» y «En aprendizaje» del perfil (sin «Qué busco» ni el resto), para juzgar la cobertura de las habilidades que exige (issues #28 y #32). Mem0 se llama sin inferencia y no extrae hechos; el juicio de cobertura es una petición de chat aparte. El juicio de cobertura se guarda solo en el catálogo local y `stack_fit` se calcula en local, de forma determinista, a partir de él. La memoria guarda además ID, empresa, URL, total y `saved_at` de cada oferta puntuada, solo en local.
- **Qué sale hacia Anthropic:** la pregunta y la fecha de hoy para interpretar; para redactar, la pregunta y, por cada oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, más los hechos del resumen. Nunca descripciones, URL, `hiring_contact` ni el perfil. Es una transferencia fuera del ordenador y posiblemente internacional. Ningún otro dato del proyecto sale hacia Anthropic.

Fuente: README.md; docs/CONSTITUTION.md; entrevista (2026-12-04), issues #11 a #14

## 2. Necesidad y proporcionalidad

- **Base jurídica propuesta:** interés legítimo de la persona usuaria en su búsqueda de empleo (RGPD 6.1.f) para el nombre y el cargo de las personas reclutadoras. No se asume la exención de actividad exclusivamente personal o doméstica (RGPD 2.2.c). La persona responsable considera la búsqueda de empleo una actividad personal y no profesional y es decisión suya: los textos no resuelven si lo es y el TJUE interpreta la excepción de forma estricta (considerando 18). Anthropic queda sujeto al RGPD por lo que hace con los datos que recibe.
- **Minimización:** se recogen solo los campos de la tarjeta y del detalle que el fin necesita. `hiring_contact` no se manda a ningún modelo ni se guarda. A Claude solo van los campos mínimos para interpretar y redactar (RGPD 25); la descripción y la URL no salen. Las URLs del log van sin consulta ni fragmento y solo conservan `/jobs/search/` y `/jobs/view/<id>` numérico. El log y el fichero de bloqueo no llevan cookies, valores de `.env`, datos del perfil de Chrome ni contenido de páginas.
- **Limitación de la finalidad:** los datos sirven solo para la lista diaria. No se combinan con otras fuentes ni se envían a otros servicios.
- **Conservación (issue #13):** las descripciones de las ofertas y sus vectores se usan 30 días desde `saved_at`. Después quedan bloqueadas durante 5 años y se suprimen con el borrado manual (`build_purge_old_offers_service`). El catálogo de ofertas (issue #16) sigue los mismos plazos y el mismo borrado: pasados 30 días desde la fecha de visto, la oferta no se busca ni se muestra. Ambos plazos son constantes de la aplicación. El estado de las ofertas, el log y el fichero de bloqueo se conservan en `data/` hasta que la persona los borra a mano. No hay borrado automático.
- **Información a las personas reclutadoras:** no reciben información individual. Se aplica la exención por esfuerzo desproporcionado (RGPD 14.5.b), con un aviso publicado en el README sobre responsable, finalidad, plazos, borrado y derechos; el aviso dice que la descripción va a la API de IA (embeddings y juicio de cobertura de sus habilidades, con el stack del perfil) y que el chat envía a Anthropic solo los campos mínimos.

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-04), issues #11 a #13

> **Hueco:** falta documentar el test de ponderación del interés legítimo (considerando 47 del RGPD) y confirmar que la exención doméstica (RGPD 2.2.c) no aplica a la búsqueda de empleo.
> **Hueco:** el plazo de 5 años de bloqueo es una decisión de la issue #13, tomada como criterio general de prescripción. No consta como plazo legal verificado.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| El perfil, el stack del perfil y las descripciones se envían a la API de IA configurada y a sus subencargados, sin contrato de encargo verificado | Media | Media | DP-10, RGPD 28; LOPDGDD 28 |
| La pregunta y los datos de las ofertas mostradas se envían a Anthropic (transferencia posiblemente fuera del EEE). La persona declara haber revisado sus condiciones; este documento no lo comprueba | Media | Media | DP-10, RGPD 28, 44 a 46 |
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
| Envío a Anthropic (chat) | Enviar solo la pregunta, los campos mínimos de las ofertas mostradas y los hechos del resumen (calculados sobre todas las coincidencias); no enviar descripciones, URL, `hiring_contact` ni perfil; la clave y el modelo solo en `.env`; URL oficial de la API fija; confirmar las condiciones de Anthropic para la cuenta de API | Implementado en la issue #16: los puertos de Claude solo reciben esos campos, la configuración rechaza clave o modelo vacíos y el adaptador no hereda `ANTHROPIC_BASE_URL`. Condiciones de Anthropic: la persona declara haberlas revisado; no se comprueba aquí |
| Datos de terceros en la pregunta | Aviso en el notebook junto a la celda de la pregunta; uso previsto: tecnologías y periodos | Implementado en la issue #16 como texto del notebook. El código no analiza la pregunta |
| Envío a la API de IA configurada | Enviar solo el perfil (embeddings), el texto de «Dominado» y «En aprendizaje» y el título y la descripción de cada oferta; no enviar `hiring_contact`; desactivar la telemetría de Mem0; confirmar el contrato de encargo (RGPD 28.3), los subencargados y las garantías de transferencia (RGPD 44 a 46) antes de usar datos reales | Implementado en la issue #13: el tipo de la memoria no declara `hiring_contact`, la telemetría de Mem0 se desactiva y los embeddings eran lo único que usaba la API; desde la issue #28 también recibe el título y la descripción de las ofertas nuevas, y desde la #32 el texto de «Dominado» y «En aprendizaje», para juzgar la cobertura de habilidades. Contrato de encargo pendiente de verificar: la persona responsable lo confirma antes de usar datos reales |
| Conservación excesiva | Uso de 30 días, bloqueo de 5 años y borrado manual con función pública; fecha `saved_at` en cada oferta guardada y en el catálogo | Implementado en la issue #13: `saved_at` en cada oferta guardada y `build_purge_old_offers_service`, que nadie ejecuta de forma automática. En la issue #16 el borrado también suprime las ofertas del catálogo con el mismo criterio |
| Falta de información | Aviso en el README con responsable, finalidad, plazos, borrado manual y que `hiring_contact` no sale de la máquina | Aviso sobre `hiring_contact` (responsable, finalidad, base, conservación y derechos) publicado en el README en la issue #12. Plazos, borrado manual y envío de la descripción y del stack a la API, publicados en el README en la issue #13. En la issue #16, la sección «Chat de ofertas» del README dice qué guarda el catálogo, qué recibe Anthropic, cómo configurarlo y sus límites (RGPD 14) |
| Exposición en logs y errores | Errores con mensaje sin valores, rutas ni cookies y con la causa técnica en `__cause__` cuando la hay; log sin cookies ni contenido; URLs saneadas | Implementado en la issue #11 para el log, el bloqueo y los errores de la sesión de Chrome: las URLs van sin consulta ni fragmento y solo se conservan completas `/jobs/search/` y `/jobs/view/<id>` numérico; el resto de rutas se reduce a su primer segmento, así que no queda el alias de ningún perfil ni de otra página. En la issue #12, `hiring_contact` solo vive en memoria. En la issue #13, los errores de memoria y de configuración nombran la variable o el campo, nunca su valor, y se relanzan sin la causa encadenada para que la traza no muestre la clave ni los textos |
| Acceso local | `.env`, `profile.md`, `criteria.yaml`, `data/` y `.job-helper/` fuera de git; Qdrant y el puerto de Chrome solo en 127.0.0.1 | Implementado en la issue #11: `.gitignore` excluye los ficheros y carpetas locales, el perfil de Chrome es dedicado y el puerto de depuración solo escucha en 127.0.0.1 mientras corre la sesión. Qdrant de la memoria escucha en `127.0.0.1:6334`, con datos en `data/mem0-qdrant`, y la configuración rechaza otro host (issue #13); el servidor debe arrancarse con ese volumen |
| Borrado incompleto | El borrado manual llega al vector de Qdrant, al historial de Mem0 y al catálogo; no hay copias de seguridad | Implementado en la issue #13: el borrado elimina el vector de Qdrant y las filas del historial de Mem0 de la oferta; repetirlo es seguro. En la issue #16 elimina también las filas del catálogo. El estado, el log y el bloqueo no se borran solos |
| Incidentes sin rastro | El freno deja bloqueo y log con la señal y la fecha | Implementado en la issue #11: `RunBrake` escribe `data/run-block` y `data/runs.jsonl`. `LinkedInOfferSource` lo consulta en cada página (issue #12); `build_daily_shortlist` lo crea en cada ejecución y su log recoge cada ejecución de la lista. Lo lanza el notebook `daily_shortlist.ipynb` |
| Combinación de fuentes | Esta DPIA y el hecho de que la memoria solo se escribe, nunca se lee para decidir | Esta evaluación; la shortlist solo escribe la memoria de ofertas y no la lee (issue #13) |

Fuente: entrevista (2026-12-04), issues #11 a #13 y #16

> **Hueco:** el cifrado del disco de la máquina no consta en el proyecto. Queda fuera de lo que el código puede garantizar.

## Registro local de trazas

- **Monitoreo local de trazas:** ninguno declarado.
- **Dónde se guardan:** no aplica.
- **Retención documentada:** no aplica.
- **Ámbito y acceso:** no aplica.

Fuente: detect de setup-compliance, sin señales de traceMonitoring (2026-12-04)

> **Hueco:** no hay monitoreo local de trazas. Si se activa, hay que describir qué trazas se guardan, dónde, cuánto tiempo y quién accede.

## Revisión

La revisa la persona responsable. Hay que repetirla si se persiste `hiring_contact`, si cambia la API o el proveedor de embeddings o de Claude, si se añade inferencia al uso de Mem0, si se envían más campos fuera de la máquina (por ejemplo, descripciones a Claude, o «Qué busco» u otras secciones del perfil a la API de IA) o si el sistema lo usa otra persona.

Fuente: entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
