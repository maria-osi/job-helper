"""Almacén local de pares de voz en `voice_corrections.jsonl`.

Una línea por par. El fichero guarda texto del CV y de la carta, así que ningún
error lleva su contenido ni encadena la causa.
"""

import json
from datetime import datetime
from pathlib import Path

from job_helper.application.correction_store import (
    CorrectionStore,
    CorrectionStoreError,
)
from job_helper.domain.voice_example import (
    DocumentKind,
    VoiceExample,
    select_recent_examples,
)

DEFAULT_CORRECTIONS_FILE = "voice_corrections.jsonl"
_UNREADABLE = "El almacén de correcciones de voz no se puede leer."
_UNWRITABLE = "El almacén de correcciones de voz no se puede escribir."


def _parse(line: str) -> VoiceExample:
    data = json.loads(line)
    values = (data["external_id"], data["draft"], data["final"])
    if not all(isinstance(v, str) for v in values):
        raise ValueError
    return VoiceExample(
        external_id=data["external_id"],
        kind=DocumentKind(data["kind"]),
        draft=data["draft"],
        final=data["final"],
        saved_at=datetime.fromisoformat(data["saved_at"]),
    )


class VoiceCorrectionsFile(CorrectionStore):
    def __init__(self, path: str | Path = DEFAULT_CORRECTIONS_FILE) -> None:
        self._path = Path(path)

    def save(self, example: VoiceExample) -> None:
        line = json.dumps(
            {
                "external_id": example.external_id,
                "kind": example.kind.value,
                "draft": example.draft,
                "final": example.final,
                "saved_at": example.saved_at.isoformat(),
            },
            ensure_ascii=False,
        )
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError:
            raise CorrectionStoreError(_UNWRITABLE) from None

    def recent(self, kind: DocumentKind, limit: int) -> tuple[VoiceExample, ...]:
        if not self._path.exists():
            return ()
        try:
            lines = self._path.read_text(encoding="utf-8").splitlines()
            examples = [_parse(line) for line in lines if line.strip()]
        except Exception:
            raise CorrectionStoreError(_UNREADABLE) from None
        return select_recent_examples(examples, kind, limit)
