"""Escapado de texto para LaTeX, en una sola pasada."""

import re

_SPECIAL = re.compile(
    r"\r\n|[\\&%$#_{}~^\u2014\u2013\u201c\u201d\u2018\u2019\x00-\x1f\x7f]"
)

_REPLACEMENTS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "\u2014": "---",
    "\u2013": "--",
    "\u201c": "``",
    "\u201d": "''",
    "\u2018": "`",
    "\u2019": "'",
    "\r\n": " ",
    "\n": " ",
    "\r": " ",
    "\t": " ",
}


def _replace(match: re.Match[str]) -> str:
    return _REPLACEMENTS.get(match.group(0), "")


def escape_latex(text: str) -> str:
    """Devuelve el texto con los caracteres especiales de LaTeX escapados.

    Lo insertado no se vuelve a escanear. Los saltos de línea pasan a espacio y
    el resto de caracteres de control se descarta.
    """
    return _SPECIAL.sub(_replace, text)
