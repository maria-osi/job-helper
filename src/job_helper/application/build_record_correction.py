"""Caso de uso: registrar las correcciones de la persona como pares de voz."""

from collections.abc import Callable, Mapping
from datetime import datetime

from job_helper.application.application_files import ApplicationFiles
from job_helper.application.correction_store import CorrectionStore
from job_helper.application.placeholder_values import check_placeholder_values
from job_helper.domain.application_text import has_changes, restore_placeholders
from job_helper.domain.voice_example import DocumentKind, VoiceExample


def build_record_correction(
    *,
    files: ApplicationFiles,
    store: CorrectionStore,
    placeholder_values: Mapping[str, str],
    clock: Callable[[], datetime],
) -> Callable[[str], tuple[DocumentKind, ...]]:
    def execute(external_id: str) -> tuple[DocumentKind, ...]:
        check_placeholder_values(placeholder_values)
        drafts = files.read_drafts(external_id)
        final = files.read_final(external_id)
        pairs = (
            (DocumentKind.CV, drafts.cv, final.cv),
            (DocumentKind.COVER_LETTER, drafts.letter, final.letter),
        )
        recorded: list[DocumentKind] = []
        for kind, draft_paragraphs, final_paragraphs in pairs:
            draft_text = "\n".join(draft_paragraphs)
            final_text = restore_placeholders(
                "\n".join(final_paragraphs), placeholder_values
            )
            if not has_changes(draft_text, final_text):
                continue
            store.save(
                VoiceExample(
                    external_id=external_id,
                    kind=kind,
                    draft=draft_text,
                    final=final_text,
                    saved_at=clock(),
                )
            )
            recorded.append(kind)
        return tuple(recorded)

    return execute
