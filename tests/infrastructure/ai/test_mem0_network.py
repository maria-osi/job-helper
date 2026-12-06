"""Red de la memoria con el cliente real de Mem0 y servidores falsos en loopback.

Los dobles de `client_factory` no pasan por `_create_client`: aquí se usa la
fábrica real, en un proceso aparte con proxies en el entorno. Qdrant y Ollama
son servidores falsos de este test.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

SECRET = "perfil-sensible-123"
REDIRECTED = 3

SCRIPT = """
import sys
from pathlib import Path

from job_helper.application.semantic_memory import SemanticMemoryError
from job_helper.infrastructure.ai.mem0_memory import Mem0SemanticMemory
from job_helper.infrastructure.ai.settings import AiSettings

qdrant_url, ollama_url, data_dir, text = sys.argv[1:]
settings = AiSettings(
    api_key="clave-de-groq",
    chat_model="modelo-x",
    qdrant_url=qdrant_url,
    ollama_url=ollama_url,
)
try:
    Mem0SemanticMemory(settings, Path(data_dir)).save_profile(text)
except SemanticMemoryError as error:
    print(error, file=sys.stderr)
    sys.exit(3)
"""


def _json(result: object) -> tuple[int, dict[str, str], bytes]:
    return 200, {}, json.dumps(result).encode("utf-8")


def qdrant_reply(method: str, path: str) -> tuple[int, dict[str, str], bytes]:
    route = path.split("?")[0]
    if route == "/collections":
        names = ("job_helper_qwen3", "mem0migrations")
        result: object = {"collections": [{"name": name} for name in names]}
    elif method == "GET" and route.count("/") == 2:
        result = {
            "status": "green",
            "optimizer_status": "ok",
            "segments_count": 1,
            "config": {
                "params": {"vectors": {"size": 1024, "distance": "Cosine"}},
                "hnsw_config": {
                    "m": 16,
                    "ef_construct": 100,
                    "full_scan_threshold": 10000,
                },
                "optimizer_config": {
                    "deleted_threshold": 0.2,
                    "vacuum_min_vector_number": 1000,
                    "default_segment_number": 0,
                    "flush_interval_sec": 5,
                },
            },
            "payload_schema": {},
        }
    elif route.endswith("/exists"):
        result = {"exists": False}
    elif route.endswith("/points/scroll"):
        result = {"points": [], "next_page_offset": None}
    else:
        result = {"operation_id": 0, "status": "completed"}
    return _json({"result": result, "status": "ok", "time": 0})


def ollama_reply(method: str, path: str) -> tuple[int, dict[str, str], bytes]:
    return _json(
        {
            "object": "list",
            "model": "qwen3-embedding:0.6b",
            "data": [{"object": "embedding", "index": 0, "embedding": [0.1] * 1024}],
            "usage": {"prompt_tokens": 1, "total_tokens": 1},
        }
    )


def save_profile(
    tmp_path: Path, qdrant_url: str, ollama_url: str, proxy_url: str
) -> subprocess.CompletedProcess[str]:
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.lower().endswith("_proxy")
        and not name.startswith(("OPENAI_", "QDRANT_", "MEM0_"))
    }
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        env[name] = env[name.lower()] = proxy_url
    env["HOME"] = str(tmp_path)
    return subprocess.run(
        [
            sys.executable,
            "-c",
            SCRIPT,
            qdrant_url,
            ollama_url,
            str(tmp_path / "data"),
            SECRET,
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )


def test_profile_never_goes_through_environment_proxies(
    tmp_path: Path, loopback: Callable
) -> None:
    qdrant = loopback(qdrant_reply)
    ollama = loopback(ollama_reply)
    proxy = loopback()

    result = save_profile(tmp_path, qdrant.url, f"{ollama.url}/v1", proxy.url)

    assert result.returncode == 0, result.stderr
    assert proxy.received == []
    embedded = [r for r in ollama.received if r.path == "/v1/embeddings"]
    assert len(embedded) == 1
    assert SECRET.encode() in embedded[0].body
    assert "clave-de-groq" not in str(embedded[0].headers)
    assert any(SECRET.encode() in r.body for r in qdrant.received)


@pytest.mark.parametrize("redirecting", ["ollama", "qdrant"])
def test_redirect_is_not_followed(
    tmp_path: Path, loopback: Callable, redirecting: str
) -> None:
    elsewhere = loopback()

    def redirect(method: str, path: str) -> tuple[int, dict[str, str], bytes]:
        return 307, {"Location": f"{elsewhere.url}{path}"}, b""

    qdrant = loopback(redirect if redirecting == "qdrant" else qdrant_reply)
    ollama = loopback(redirect if redirecting == "ollama" else ollama_reply)

    result = save_profile(tmp_path, qdrant.url, f"{ollama.url}/v1", elsewhere.url)

    assert result.returncode == REDIRECTED, result.stderr
    if redirecting == "ollama":
        assert [r.path for r in ollama.received] == ["/v1/embeddings"]
    else:
        assert qdrant.received
    assert elsewhere.received == []
    assert SECRET not in result.stderr
