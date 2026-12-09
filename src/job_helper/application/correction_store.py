"""Puerto del almacén local de pares de voz (borrador, versión final)."""

from typing import Protocol

from job_helper.domain.voice_example import DocumentKind, VoiceExample


class CorrectionStoreError(Exception):
    """Fallo del almacén. El mensaje es fijo y no lleva su contenido."""


class CorrectionStore(Protocol):
    def save(self, example: VoiceExample) -> None: ...

    def recent(self, kind: DocumentKind, limit: int) -> tuple[VoiceExample, ...]:
        """Los `limit` pares más recientes del tipo, del más reciente al más antiguo."""
        ...
