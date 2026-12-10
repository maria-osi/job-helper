"""Valores de los marcadores de contacto y comprobación de que están todos."""

from collections.abc import Mapping

from job_helper.domain.application_text import EMAIL_MARKER, PHONE_MARKER

PLACEHOLDER_VARIABLES = {EMAIL_MARKER: "CV_EMAIL", PHONE_MARKER: "CV_PHONE"}


class PlaceholderValueError(Exception):
    """Falta el valor de un marcador. Lleva solo el nombre de la variable."""

    def __init__(self, variable: str) -> None:
        super().__init__(f"Falta el valor de {variable}.")
        self.variable = variable


def check_placeholder_values(values: Mapping[str, str]) -> None:
    for marker, variable in PLACEHOLDER_VARIABLES.items():
        if not values.get(marker, "").strip():
            raise PlaceholderValueError(variable)
