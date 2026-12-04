"""Memoria sobre Mem0 con un cliente falso: sin red, sin Qdrant."""

import subprocess
import sys
from pathlib import Path
from typing import Any

from job_helper.application.semantic_memory import MemorizedOffer
from job_helper.infrastructure.ai.mem0_memory import (
    Mem0SemanticMemory,
    build_mem0_config,
)
from job_helper.infrastructure.ai.settings import AiSettings

SETTINGS = AiSettings(api_base_url="https://api.example.com", api_key="k")


class FakeClient:
    def __init__(self) -> None:
        self.added: list[tuple[str, dict[str, Any]]] = []

    def add(self, text: str, **kwargs: Any) -> None:
        self.added.append((text, kwargs))


def test_config_and_payload_without_hiring_contact(tmp_path: Path) -> None:
    config = build_mem0_config(SETTINGS, tmp_path)
    client = FakeClient()
    memory = Mem0SemanticMemory(SETTINGS, tmp_path, lambda *_: client)

    memory.save_offer(
        MemorizedOffer(
            linkedin_id="1",
            title="Backend",
            company="Acme",
            url="https://www.linkedin.com/jobs/view/1",
            description="APIs",
            total=80,
        )
    )

    assert config["vector_store"]["config"]["port"] == 6334
    assert config["embedder"]["config"]["model"] == "text-embedding-3-small"
    text, kwargs = client.added[0]
    assert kwargs["infer"] is False
    assert "hiring_contact" not in kwargs["metadata"]
    assert kwargs["metadata"]["saved_at"].endswith("Z")
    assert "hiring_contact" not in MemorizedOffer.__dataclass_fields__


def test_import_creates_no_files(tmp_path: Path) -> None:
    code = (
        "import sys, job_helper.infrastructure.ai.mem0_memory;"
        "sys.exit(1 if 'mem0' in sys.modules else 0)"
    )

    result = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True
    )

    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []
