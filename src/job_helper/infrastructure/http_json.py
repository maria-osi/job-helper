"""Cliente HTTP JSON sobre la biblioteca estándar."""

import json
from collections.abc import Mapping
from json import JSONDecodeError
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class JsonHttpError(Exception):
    """Fallo HTTP sin incluir URL, cuerpo ni credenciales en el mensaje."""

    def __init__(self, reason: str, *, status: int | None = None) -> None:
        super().__init__(f"La petición JSON falló: {reason}.")
        self.reason = reason
        self.status = status


class UrlLibJsonClient:
    """Implementa `JsonHttpClient` sin añadir dependencias al proyecto."""

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: object | None = None,
    ) -> object:
        payload = None
        request_headers = dict(headers or {})
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")
        request_headers.setdefault("Accept", "application/json")
        request = Request(
            url,
            data=payload,
            headers=request_headers,
            method=method.upper(),
        )
        try:
            with urlopen(request, timeout=30) as response:  # noqa: S310
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raise JsonHttpError("http_error", status=error.code) from error
        except (URLError, TimeoutError) as error:
            raise JsonHttpError("connection_error") from error
        except (JSONDecodeError, UnicodeDecodeError) as error:
            raise JsonHttpError("invalid_json") from error
