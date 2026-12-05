# Constitución

## Objetivo

Recibir cada día, solo para mí, las 5 ofertas de LinkedIn que mejor encajan con mi perfil, sin repetir las que ya vi.

## Alcance

- **Dentro:** leer LinkedIn en solo lectura con pausas humanas; extraer con un modelo de la API de IA las tecnologías que exige cada oferta nueva y puntuar las ofertas de forma determinista a partir de esa extracción guardada, mi perfil y mis criterios locales; recordar el estado de cada oferta; guardar una memoria semántica local y un catálogo local de las ofertas puntuadas; responder en un notebook a preguntas sobre ese catálogo con un modelo de lenguaje (Claude); mostrar el resultado en notebooks.
- **Fuera:** iniciar sesión de forma automática; escribir en LinkedIn (mensajes, conexiones, candidaturas); uso multiusuario; ocultar la automatización ante LinkedIn.

## Principios

- Solo lectura en LinkedIn.
- El freno de emergencia nunca se desbloquea solo: lo borra la persona a mano.
- El perfil, los criterios y los datos se quedan en local y fuera de git. Solo salen datos hacia dos APIs externas:
  - La API de IA configurada recibe el texto del perfil y el título y la descripción de cada oferta guardada para calcular embeddings, y el título y la descripción de cada oferta nueva (sin el perfil) para extraer sus tecnologías.
  - La API de Anthropic (Claude) recibe la pregunta del chat, por oferta mostrada, ID, título, empresa, modalidad, salario, total y subpuntuaciones, y los hechos del resumen (se calculan sobre todas las coincidencias), nunca descripciones, URL, `hiring_contact` ni el perfil.
- Ningún secreto ni dato personal aparece en logs ni en mensajes de error.
- El dominio no hace entrada ni salida.
- Los tests no usan red, LinkedIn ni servicios reales.
- La solución más simple que cumpla la issue.

## Datos personales

- **Rol en el tratamiento:** responsable.
- **Interesados:** yo, como persona usuaria, y las personas reclutadoras cuyo nombre y cargo aparecen en las ofertas públicas de LinkedIn. No hay menores de 14 años.
- **Categorías especiales:** no.
- **Estado de la DPIA:** pendiente.
