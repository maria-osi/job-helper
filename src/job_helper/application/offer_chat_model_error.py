"""Error del modelo que interpreta preguntas y redacta respuestas."""


class OfferChatModelError(Exception):
    """Fallo del modelo. El mensaje no lleva preguntas, ofertas ni respuestas."""
