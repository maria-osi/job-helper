<!-- setup-compliance sha256=e837e50170f6b5386e3b8527f6a560a1cb6a074c03022862f6cec28d951e2602 -->
# Clasificación según el AI Act

Reglamento (UE) 2024/1689, CELEX 32024R1689. Fecha: 2026-12-04.

## Sistema evaluado

- **Descripción:** job-helper puntúa ofertas de LinkedIn y entrega una lista diaria de hasta cinco. La puntuación es determinista a partir del juicio de cobertura de habilidades guardado de cada oferta. Tiene dos componentes de IA, ambos de terceros. El primero (issues #13 y #28) es la API de IA configurada: calcula los embeddings `text-embedding-3-small` que Mem0 usa para una memoria semántica en un Qdrant local (Mem0 se llama sin inferencia y no genera texto) y, con una petición de chat aparte, juzga las habilidades de cada oferta nueva a partir de su título y su descripción y si el texto de «Dominado» y «En aprendizaje» del perfil las cubre (completa, parcial o nada), sin «Qué busco» ni el resto del perfil. El segundo (issue #16) es un chat de ofertas en `notebooks/offer_chat.ipynb`: Claude, con la API de Anthropic, interpreta una pregunta en lenguaje natural y redacta el resumen y una frase de por qué encaja cada oferta. El código, sin modelo, elige y ordena las ofertas del catálogo local y calcula los hechos del resumen. Hacia Anthropic salen la pregunta, por oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, y los hechos del resumen (se calculan sobre todas las coincidencias); nunca descripciones, URL, `hiring_contact` ni el perfil. No hay modelo propio ni entrenamiento.
- **Rol de la persona responsable:** se considera solo usuaria del chat, en una actividad personal no profesional (su propia búsqueda de empleo), y no proveedora. No pone el sistema a disposición de nadie. Es una posición suya: los textos no resuelven expresamente el caso de quien desarrolla un sistema y lo usa solo para sí (arts. 3.3, 3.4 y 3.11), así que la exclusión del art. 2.10, que alcanza a los responsables del despliegue y no a los proveedores, no queda confirmada. Con Claude, la persona integra un modelo ajeno en un sistema propio, lo que encaja con «proveedor posterior» (art. 3.68) respecto de Anthropic; el art. 50 no cambia por usar Claude y la duda sigue igual.

Fuente: docs/CONSTITUTION.md, sección «Objetivo» y «Alcance»; pyproject.toml; `src/job_helper/infrastructure/ai/`; `notebooks/offer_chat.ipynb`; entrevista (2026-12-04); issues #13 y #16

## Categoría propuesta

- **Categoría:** riesgo mínimo.
- **Motivo:** ninguna práctica del art. 5 aplica; el sistema no es un producto del anexo I; el anexo III, punto 4.a, cubre sistemas que usa quien contrata para seleccionar o evaluar candidatos, y aquí el sistema puntúa ofertas para la candidata; el chat de ofertas genera texto (un resumen y frases) que ve solo su autora, sin riesgo para terceros; no genera audio, imagen ni vídeo.
- **Artículos y anexos:** art. 5, art. 6.1 y 6.2, anexo I, anexo III punto 4, art. 50.

La persona confirmó la categoría en la entrevista.

Fuente: entrevista (2026-12-04)

## Recorrido de la clasificación

| Paso | Pregunta | Respuesta | Artículo |
| --- | --- | --- | --- |
| 1 | Prácticas prohibidas | No. No manipula, no explota vulnerabilidades, no puntúa ni clasifica a personas por su comportamiento, no usa biometría ni infiere emociones. | art. 5 |
| 2 | Producto del anexo I | No. Es software de uso personal, sin producto regulado. | art. 6.1, anexo I |
| 3 | Ámbito del anexo III | No. El punto 4.a se refiere a la contratación o selección de personas físicas por quien contrata. El sistema puntúa ofertas, no candidatos, y lo usa la candidata. | art. 6.2, anexo III |
| 4 | Excepciones | No aplica, porque el paso 3 no dio alto riesgo. | art. 6.3 y 6.4 |
| 5 | Transparencia | Sí, con dos excepciones que invoca la persona responsable. El chat interactúa con una persona y genera texto, así que el art. 50.1 y 50.2 se miran (ver «Transparencia del chat de ofertas»). No genera audio, imagen ni vídeo y no reconoce emociones. Los embeddings no son contenido generado y no cambian la clasificación. El juicio de cobertura es una etiqueta interna que no se muestra como texto generado y sobre la que `stack_fit` se calcula de forma determinista. | art. 50 |

Fuente: entrevista (2026-12-04)

## Transparencia del chat de ofertas

- **Art. 50.1 (interacción con una persona):** la persona responsable invoca la excepción de que la interacción es evidente: es la única usuaria, construyó el sistema y lo configura. Es decisión suya.
- **Art. 50.2 (contenido sintético):** invoca la excepción de que el sistema «no altera sustancialmente los datos de entrada ni su semántica»: el modelo solo redacta el resumen y las frases a partir de ofertas ya puntuadas. Es decisión suya. La lectura de esa excepción para un resumen no está resuelta por los textos. Por eso el marcado legible por máquina del art. 50.2 no se exige aquí.
- **Marca visible:** aunque la excepción haga innecesario el aviso, cada respuesta que muestra `notebooks/offer_chat.ipynb`, con ofertas o sin ellas, lleva la marca «Texto generado por un modelo de IA (Claude)». Un fallo no la lleva, porque no muestra texto del modelo.
- **Duda abierta:** que la persona sea solo usuaria (art. 2.10) y que la excepción del art. 50.2 cubra un resumen no los confirman los textos. La persona responsable asume ambas posiciones.
- **Actividad personal:** la persona considera la búsqueda de empleo una actividad personal y no profesional (AI Act arts. 2.10 y 3.4; RGPD 2.2.c). Es decisión suya: los textos no resuelven si buscar empleo cuenta como actividad sin conexión con una actividad profesional, y el TJUE interpreta la excepción doméstica de forma estricta (RGPD, considerando 18). `docs/dpia.md` no asume la excepción doméstica del RGPD.
- **Reglamento (UE) 2026/1744 (CELEX 32026R1744):** no cambia la fecha de aplicación del art. 50.1 y 50.2; el art. 113 sigue situando la aplicación general en 2026-08-02. El art. 111.4 nuevo, sobre sistemas ya comercializados antes de esa fecha, no afecta a este chat.
- **Condiciones de Anthropic:** la persona declara haber revisado las condiciones de Anthropic para su cuenta de API (rol, contrato de encargo, conservación, entrenamiento y base de la transferencia fuera del EEE). Es una verificación suya que este documento no comprueba.

Fuente: Reglamento (UE) 2024/1689, arts. 2.10, 3.3, 3.4, 3.11, 3.68, 50, 111.4 y 113; Reglamento (UE) 2026/1744; respuestas a las consultas legales CL-01 a CL-03 de la issue #16

## Obligaciones asociadas

El Reglamento no impone obligaciones específicas al riesgo mínimo, más allá de las de alfabetización en IA y de los códigos de conducta voluntarios. Esas obligaciones se dirigen a proveedores y a responsables del despliegue; la persona responsable usa el sistema en una actividad personal no profesional. Revisa si el uso cambia. La transparencia del chat se trata en la sección anterior.

Fuente: Reglamento (UE) 2024/1689, arts. 4 y 95; assets/ai-act-classification.md, paso 6

## Siguiente revisión

Vuelve a clasificar si el sistema empieza a puntuar o filtrar personas, si lo usa otra persona o una organización, si el modelo pasa a actuar sobre las ofertas o sobre LinkedIn, si se añade inferencia de Mem0, si el chat deja de ser de uso personal, o si hace algo con las personas reclutadoras más allá de leer su nombre y cargo.

Fuente: entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
