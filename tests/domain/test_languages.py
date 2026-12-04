"""Diccionario cerrado de idiomas."""

from job_helper.domain.languages import LANGUAGE_NAMES

EXPECTED: dict[str, frozenset[str]] = {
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


def test_language_dictionary() -> None:
    assert LANGUAGE_NAMES == EXPECTED
    assert all(isinstance(names, frozenset) for names in LANGUAGE_NAMES.values())
