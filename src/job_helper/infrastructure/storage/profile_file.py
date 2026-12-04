"""Lee `profile.md`. Ni el mensaje de error ni los logs llevan su texto."""

from pathlib import Path

from job_helper.application.profile_source import ProfileSource

DEFAULT_PROFILE_PATH = "profile.md"


class ProfileFileError(Exception):
    """Error técnico al leer el perfil.

    `reason`: `file_not_found` o `file_unreadable`.
    """

    def __init__(self, path: Path, reason: str, message: str) -> None:
        super().__init__(message)
        self.path = path
        self.reason = reason


class FileProfileSource(ProfileSource):
    def __init__(self, path: str | Path = DEFAULT_PROFILE_PATH) -> None:
        self._path = Path(path)

    def read(self) -> str:
        try:
            return self._path.read_text(encoding="utf-8")
        except FileNotFoundError as error:
            raise ProfileFileError(
                self._path,
                "file_not_found",
                f"No existe el perfil {self._path}.",
            ) from error
        except (OSError, UnicodeDecodeError) as error:
            raise ProfileFileError(
                self._path,
                "file_unreadable",
                f"No se puede leer el perfil {self._path}.",
            ) from error
