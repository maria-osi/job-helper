<!-- setup-compliance sha256=e837e50170f6b5386e3b8527f6a560a1cb6a074c03022862f6cec28d951e2602 -->
# Clasificación según el AI Act

Reglamento (UE) 2024/1689, CELEX 32024R1689. Fecha: 2026-12-04.

## Sistema evaluado

- **Descripción:** job-helper puntúa ofertas de LinkedIn de forma determinista, sin modelo, y entrega una lista diaria de hasta cinco. Hoy no usa ningún componente de IA. El único previsto (issue #13) son los embeddings `text-embedding-3-small` de la API de OpenCode, que Mem0 usa para una memoria semántica local en Qdrant. Mem0 se llama sin inferencia y no extrae hechos. El modelo es de un tercero: no hay modelo propio ni entrenamiento.
- **Rol de la persona responsable:** persona usuaria de un modelo de tercero en una actividad personal no profesional (su propia búsqueda de empleo). No es proveedora de ningún sistema de IA y no lo pone a disposición de nadie.

Fuente: docs/CONSTITUTION.md, sección «Objetivo» y «Alcance»; pyproject.toml (sin dependencias de IA hoy); entrevista (2026-12-04)

> **Hueco:** el componente de IA aún no existe en el código. La descripción refleja el diseño de la issue #13 y debe revisarse cuando se implemente.

## Categoría propuesta

- **Categoría:** riesgo mínimo.
- **Motivo:** ninguna práctica del art. 5 aplica; el sistema no es un producto del anexo I; el anexo III, punto 4.a, cubre sistemas que usa quien contrata para seleccionar o evaluar candidatos, y aquí el sistema puntúa ofertas para la candidata; no hay chatbot ni contenido sintético.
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
| 5 | Transparencia | No. No interactúa con personas como chatbot, no genera audio, imagen, vídeo ni texto sintético, no reconoce emociones. Los embeddings no son contenido generado. | art. 50 |

Fuente: entrevista (2026-12-04)

## Obligaciones asociadas

El Reglamento no impone obligaciones específicas al riesgo mínimo, más allá de las de alfabetización en IA y de los códigos de conducta voluntarios. Esas obligaciones se dirigen a proveedores y a responsables del despliegue; la persona responsable usa el sistema en una actividad personal no profesional. Revisa si el uso cambia.

Fuente: Reglamento (UE) 2024/1689, arts. 4 y 95; assets/ai-act-classification.md, paso 6

## Siguiente revisión

Vuelve a clasificar si el sistema empieza a puntuar o filtrar personas, si lo usa otra persona o una organización, si añade un modelo que genere texto o actúe sobre las ofertas (inferencia de Mem0 o un chat), o si hace algo con las personas reclutadoras más allá de leer su nombre y cargo.

Fuente: entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
