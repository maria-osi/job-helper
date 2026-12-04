"""Diccionario cerrado de idiomas y detección de idiomas no aceptados."""

from job_helper.domain.text_match import contains_term, normalize

LANGUAGE_NAMES: dict[str, frozenset[str]] = {
    "espanol": frozenset({"español", "castellano", "spanish"}),
    "ingles": frozenset({"inglés", "english"}),
    "aleman": frozenset({"alemán", "german"}),
    "frances": frozenset({"francés", "french"}),
    "italiano": frozenset({"italiano", "italian"}),
    "portugues": frozenset({"portugués", "portuguese"}),
    "catalan": frozenset({"catalán", "catalan"}),
    "euskera": frozenset({"euskera", "vasco", "basque"}),
    "gallego": frozenset({"gallego", "galician"}),
    "chino": frozenset({"chino", "mandarín", "chinese", "mandarin"}),
    "japones": frozenset({"japonés", "japanese"}),
    "neerlandes": frozenset({"neerlandés", "holandés", "dutch"}),
    "arabe": frozenset({"árabe", "arabic"}),
    "ruso": frozenset({"ruso", "russian"}),
    "polaco": frozenset({"polaco", "polish"}),
    "rumano": frozenset({"rumano", "romanian"}),
    "coreano": frozenset({"coreano", "korean"}),
    "turco": frozenset({"turco", "turkish"}),
    "griego": frozenset({"griego", "greek"}),
    "sueco": frozenset({"sueco", "swedish"}),
    "danes": frozenset({"danés", "danish"}),
    "noruego": frozenset({"noruego", "norwegian"}),
    "fines": frozenset({"finés", "finlandés", "finnish"}),
    "checo": frozenset({"checo", "czech"}),
    "hungaro": frozenset({"húngaro", "hungarian"}),
    "hebreo": frozenset({"hebreo", "hebrew"}),
    "hindi": frozenset({"hindi"}),
    "ucraniano": frozenset({"ucraniano", "ukrainian"}),
}


def mentions_unaccepted_language(
    text: str, accepted_languages: tuple[str, ...]
) -> bool:
    """Dice si `text` menciona un idioma del diccionario que no está aceptado.

    Aceptar un nombre de un idioma acepta sus demás nombres. Un aceptado que
    no coincide con ningún nombre del diccionario no acepta ningún idioma.
    """
    accepted = {normalize(name) for name in accepted_languages}
    for names in LANGUAGE_NAMES.values():
        if any(normalize(name) in accepted for name in names):
            continue
        if any(contains_term(text, name) for name in names):
            return True
    return False
