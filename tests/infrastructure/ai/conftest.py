"""Servidores HTTP falsos en loopback, que apuntan lo que reciben."""

import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

Reply = tuple[int, dict[str, str], bytes]
Responder = Callable[[str, str], Reply]


@dataclass
class Received:
    method: str
    path: str
    headers: dict[str, str]
    body: bytes


@dataclass
class LoopbackServer:
    port: int
    received: list[Received] = field(default_factory=list)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"


def _empty(method: str, path: str) -> Reply:
    return 200, {}, b"{}"


@pytest.fixture
def loopback() -> Iterator[Callable[..., LoopbackServer]]:
    """Fábrica de servidores; todos se paran al acabar el test."""
    servers: list[ThreadingHTTPServer] = []

    def start(responder: Responder = _empty) -> LoopbackServer:
        class Handler(BaseHTTPRequestHandler):
            def _serve(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length)
                record.received.append(
                    Received(self.command, self.path, dict(self.headers), body)
                )
                status, headers, payload = responder(self.command, self.path)
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            do_GET = do_POST = do_PUT = do_DELETE = do_CONNECT = _serve

            def log_message(self, *args: object) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        record = LoopbackServer(port=server.server_address[1])
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return record

    yield start

    for server in servers:
        server.shutdown()
        server.server_close()
