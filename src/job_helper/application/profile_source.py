"""Puerto que entrega el texto del perfil."""

from typing import Protocol


class ProfileSource(Protocol):
    def read(self) -> str: ...
