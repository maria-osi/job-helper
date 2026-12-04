"""Comparación de texto sin mayúsculas ni tildes y por palabra completa."""

import unicodedata


def normalize(text: str) -> str:
    """Descompone en NFD, quita las marcas `Mn` y aplica `casefold`."""
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return without_marks.casefold()


def _is_word_char(char: str) -> bool:
    return unicodedata.category(char)[0] in ("L", "N")


def contains_term(text: str, term: str) -> bool:
    """Dice si `term` aparece en `text` como palabra completa.

    Ambos se normalizan. Un término vacío no coincide. En cada aparición,
    el carácter anterior y el posterior faltan o no son letra ni número.
    """
    needle = normalize(term)
    if not needle:
        return False
    haystack = normalize(text)
    start = haystack.find(needle)
    while start != -1:
        end = start + len(needle)
        before_ok = start == 0 or not _is_word_char(haystack[start - 1])
        after_ok = end == len(haystack) or not _is_word_char(haystack[end])
        if before_ok and after_ok:
            return True
        start = haystack.find(needle, start + 1)
    return False
