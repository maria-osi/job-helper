# Constitución

## Objetivo

Recibir cada día, solo para mí, las 5 ofertas de LinkedIn que mejor encajan con mi perfil, sin repetir las que ya vi.

## Alcance

- **Dentro:** leer LinkedIn con pausas humanas, escribiendo solo las palabras de la búsqueda en su cuadro de búsqueda; juzgar con un modelo de lenguaje de Groq qué habilidades exige cada oferta nueva y si mi stack las cubre, y puntuar las ofertas de forma determinista a partir de ese juicio guardado y de mis criterios locales; recordar el estado de cada oferta; guardar una memoria semántica local y un catálogo local de las ofertas puntuadas; responder en un notebook a preguntas sobre ese catálogo con ese mismo proveedor; mostrar el resultado en notebooks.
- **Fuera:** iniciar sesión de forma automática; hacer clic en LinkedIn; escribir en LinkedIn fuera del cuadro de búsqueda (mensajes, conexiones, candidaturas); uso multiusuario; ocultar la automatización ante LinkedIn.

## Principios

- Solo lectura en LinkedIn, con una única excepción: escribir las palabras de la búsqueda en el cuadro de búsqueda y enviarla. Sigue prohibido hacer clic, aplicar a ofertas, enviar mensajes e iniciar sesión.
- El freno de emergencia nunca se desbloquea solo: lo borra la persona a mano.
- El perfil, los criterios y los datos se guardan en local y fuera de git. Para el modelo, solo salen datos hacia una API externa, la de Groq:
  - Para juzgar la cobertura de habilidades recibe el título y la descripción de cada oferta nueva y el texto de las secciones «Dominado» y «En aprendizaje» del perfil (sin «Qué busco» ni el resto del perfil). `stack_fit` es determinista sobre el juicio guardado.
  - Para el chat recibe la pregunta, la fecha de hoy, por oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, y los hechos del resumen (se calculan sobre todas las coincidencias). El chat no envía descripciones, URL ni el perfil.
  - Nunca recibe `hiring_contact`.
- Los embeddings se calculan en local con Ollama, que no se usa para nada más.
- Ningún secreto ni dato personal aparece en logs ni en mensajes de error.
- El dominio no hace entrada ni salida.
- Los tests no usan red, LinkedIn ni servicios reales.
- La solución más simple que cumpla la issue.

## Datos personales

- **Rol en el tratamiento:** responsable.
- **Interesados:** yo, como persona usuaria, y las personas reclutadoras cuyo nombre y cargo aparecen en las ofertas públicas de LinkedIn. No hay menores de 14 años.
- **Categorías especiales:** no.
- **Estado de la DPIA:** pendiente.
