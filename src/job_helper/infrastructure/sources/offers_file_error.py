"""Error del fichero de ofertas."""

_MESSAGES: dict[str, str] = {
    "file_not_found": "El fichero de ofertas no existe.",
    "file_unreadable": "El fichero de ofertas no se puede leer como un libro de Excel.",
    "lock_file": "La ruta de ofertas es un fichero de bloqueo de Excel (~$).",
    "sheet_missing": "Falta una hoja obligatoria en el fichero de ofertas.",
    "header_missing": "Falta una cabecera obligatoria en el fichero de ofertas.",
}


class OffersFileError(Exception):
    """Fallo al leer el libro de ofertas.

    `reason` es uno de `file_not_found`, `file_unreadable`, `lock_file`,
    `sheet_missing` y `header_missing`. `sheet` y `header` nombran la hoja y la
    cabecera que faltan. El mensaje no lleva rutas ni contenido de celdas.
    """

    def __init__(
        self, reason: str, *, sheet: str | None = None, header: str | None = None
    ) -> None:
        detail = "".join(
            f" {label}: {value}."
            for label, value in (("Hoja", sheet), ("Cabecera", header))
            if value
        )
        super().__init__(f"{_MESSAGES[reason]}{detail}")
        self.reason = reason
        self.sheet = sheet
        self.header = header
