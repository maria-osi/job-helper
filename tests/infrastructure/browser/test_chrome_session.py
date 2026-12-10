"""`ChromeSession` lanza y conecta Chrome con dobles: sin Chrome, Playwright ni red."""

import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.browser_session import KeepOpenSession
from job_helper.infrastructure.browser.chrome_session import (
    ChromeSession,
    ChromeSessionError,
)


class FakeProcess:
    def __init__(self, exit_code: int | None = None) -> None:
        self.exit_code = exit_code
        self.terminated = False
        self.killed = False
        self.waited = False

    def poll(self) -> int | None:
        return self.exit_code

    def terminate(self) -> None:
        self.terminated = True
        self.exit_code = 0

    def kill(self) -> None:
        self.killed = True
        self.exit_code = -9

    def wait(self, timeout: float | None = None) -> int:
        self.waited = True
        return self.exit_code or 0


class FakeLauncher:
    def __init__(
        self,
        *,
        error: OSError | None = None,
        dying: set[int] | None = None,
        taken: set[int] | None = None,
        exit_on_launch: bool = False,
    ) -> None:
        self.exit_on_launch = exit_on_launch
        self.error = error
        self.dying = dying or set()
        self.taken = taken if taken is not None else set()
        self.calls: list[list[str]] = []
        self.processes: list[FakeProcess] = []

    def launch(self, args: Sequence[str]) -> FakeProcess:
        if self.error is not None:
            raise self.error
        self.calls.append(list(args))
        port = (
            int(args[0].removeprefix("--remote-debugging-port="))
            if (args[0].startswith("--remote-debugging-port="))
            else None
        )
        process = FakeProcess(exit_code=1 if self.exit_on_launch else None)
        if port in self.dying:
            self.taken.add(port)
            process.exit_code = 1
        self.processes.append(process)
        return process


class FakePage:
    url = "https://www.linkedin.com/jobs/search/"

    def goto(self, url: str) -> None:
        pass

    def title(self) -> str:
        return "Búsqueda"

    def content(self) -> str:
        return "<html></html>"

    def scroll(self, pixels: int) -> None:
        pass

    def frame_urls(self) -> tuple[str, ...]:
        return ()

    def clear_search(self) -> None:
        pass

    def type_character(self, character: str) -> None:
        pass

    def submit_search(self) -> None:
        pass


class FakeConnection:
    def __init__(
        self, cookies: list[dict[str, Any]] | None = None, webdriver: bool = False
    ) -> None:
        self._cookies = [{"name": "li_at"}] if cookies is None else cookies
        self._webdriver = webdriver
        self.closed = False
        self.detached = 0
        self.fake_page = FakePage()

    def cookies(self, url: str) -> list[dict[str, Any]]:
        return self._cookies

    def is_webdriver(self) -> bool:
        return self._webdriver

    def page(self) -> FakePage:
        return self.fake_page

    def detach(self) -> None:
        self.detached += 1

    def close(self) -> None:
        self.closed = True


class FakeConnector:
    def __init__(
        self, connection: FakeConnection | None = None, error: Exception | None = None
    ) -> None:
        self.connection = connection or FakeConnection()
        self.error = error
        self.ports: list[int] = []

    def connect(self, port: int) -> FakeConnection:
        self.ports.append(port)
        if self.error is not None:
            raise self.error
        return self.connection


def make_session(
    tmp_path: Path,
    *,
    launcher: FakeLauncher | None = None,
    connector: FakeConnector | None = None,
    ports: Sequence[int] = (9222, 9223, 9224),
) -> tuple[ChromeSession, FakeLauncher, FakeConnector]:
    launcher = launcher or FakeLauncher()
    connector = connector or FakeConnector()
    queue = iter(ports)
    session = ChromeSession(
        launcher=launcher,
        connector=connector,
        find_port=lambda: next(queue),
        port_is_free=lambda port: port not in launcher.taken,
        profile_dir=tmp_path / "profile",
        data_dir=tmp_path / "data",
        ready_polls=3,
        wait=lambda seconds: None,
    )
    return session, launcher, connector


def port_file(tmp_path: Path) -> Path:
    return tmp_path / "data" / "chrome-port"


def test_connect_launches_plain_chrome_and_writes_port(tmp_path: Path) -> None:
    session, launcher, _ = make_session(tmp_path)

    session.connect()

    assert launcher.calls == [
        ["--remote-debugging-port=9222", f"--user-data-dir={tmp_path / 'profile'}"]
    ]
    assert port_file(tmp_path).read_text() == "9222"


def test_connect_retries_with_another_port(tmp_path: Path) -> None:
    session, launcher, connector = make_session(
        tmp_path, launcher=FakeLauncher(dying={9222})
    )

    session.connect()

    assert len(launcher.calls) == 2
    assert connector.ports == [9223]
    assert port_file(tmp_path).read_text() == "9223"


def test_connect_fails_when_ports_are_exhausted(tmp_path: Path) -> None:
    launcher = FakeLauncher(dying={9222, 9223, 9224})
    session, _, _ = make_session(tmp_path, launcher=launcher)

    with pytest.raises(ChromeSessionError) as error:
        session.connect()

    assert error.value.reason == "port_unavailable"
    assert not port_file(tmp_path).exists()
    assert all(process.poll() is not None for process in launcher.processes)


def test_connect_overwrites_stale_port_file(tmp_path: Path) -> None:
    port_file(tmp_path).parent.mkdir()
    port_file(tmp_path).write_text("1111")
    session, _, connector = make_session(tmp_path)

    session.connect()

    assert connector.ports == [9222]
    assert port_file(tmp_path).read_text() == "9222"


def test_chrome_not_found_raises_session_error(tmp_path: Path) -> None:
    cause = FileNotFoundError("sin chrome")
    session, _, _ = make_session(tmp_path, launcher=FakeLauncher(error=cause))

    with pytest.raises(ChromeSessionError) as connect_error:
        session.connect()
    with pytest.raises(ChromeSessionError) as login_error:
        session.first_login()

    for error in (connect_error, login_error):
        assert error.value.__cause__ is cause
        assert str(tmp_path) not in str(error.value)


@pytest.mark.parametrize("failure", ["process_exit", "cdp_refuses"])
def test_process_exit_or_cdp_failure_cleans_up(tmp_path: Path, failure: str) -> None:
    refusal = ConnectionError("rechazada")
    launcher = FakeLauncher(exit_on_launch=failure == "process_exit")
    session, _, _ = make_session(
        tmp_path, launcher=launcher, connector=FakeConnector(error=refusal)
    )

    with pytest.raises(ChromeSessionError) as error:
        session.connect()

    expected = "process_exited" if failure == "process_exit" else "cdp_failed"
    assert error.value.reason == expected
    assert error.value.__cause__ is not None
    assert all(process.poll() is not None for process in launcher.processes)
    assert not port_file(tmp_path).exists()


def test_missing_li_at_points_to_first_login(tmp_path: Path) -> None:
    connection = FakeConnection(cookies=[{"name": "otra"}])
    session, launcher, _ = make_session(tmp_path, connector=FakeConnector(connection))

    with pytest.raises(ChromeSessionError) as error:
        session.connect()

    assert error.value.reason == "session_missing"
    assert "job-helper-first-login" in str(error.value)
    assert launcher.processes[0].terminated


def test_expired_li_at_counts_as_present(tmp_path: Path) -> None:
    connection = FakeConnection(cookies=[{"name": "li_at", "expires": 1}])
    session, _, _ = make_session(tmp_path, connector=FakeConnector(connection))

    session.connect()

    assert port_file(tmp_path).exists()


def test_webdriver_true_is_rejected(tmp_path: Path) -> None:
    connection = FakeConnection(webdriver=True)
    session, launcher, _ = make_session(tmp_path, connector=FakeConnector(connection))

    with pytest.raises(ChromeSessionError) as error:
        session.connect()

    assert error.value.reason == "webdriver_detected"
    assert launcher.processes[0].terminated
    assert not port_file(tmp_path).exists()


def test_close_is_idempotent(tmp_path: Path) -> None:
    make_session(tmp_path)[0].close()
    session, launcher, connector = make_session(tmp_path)
    session.connect()

    session.close()
    session.close()

    assert launcher.processes[0].terminated
    assert connector.connection.closed
    assert not port_file(tmp_path).exists()


def test_close_runs_every_step_then_raises(tmp_path: Path) -> None:
    session, launcher, connector = make_session(tmp_path)
    session.connect()

    def fail() -> None:
        raise subprocess.SubprocessError("no termina")

    launcher.processes[0].terminate = fail  # type: ignore[method-assign]

    with pytest.raises(subprocess.SubprocessError):
        session.close()

    assert connector.connection.closed
    assert not port_file(tmp_path).exists()


def test_keep_open_does_not_terminate(tmp_path: Path) -> None:
    session, launcher, connector = make_session(tmp_path)
    session.connect()
    process = launcher.processes[0]

    session.keep_open()
    session.keep_open()

    assert not process.terminated
    assert not process.killed
    assert connector.connection.detached == 1
    assert not connector.connection.closed
    assert not port_file(tmp_path).exists()


def test_keep_open_without_session(tmp_path: Path) -> None:
    session, launcher, connector = make_session(tmp_path)

    session.keep_open()

    assert launcher.processes == []
    assert connector.connection.detached == 0
    session.close()
    session.keep_open()


def test_keep_open_after_close_does_nothing(tmp_path: Path) -> None:
    session, _, connector = make_session(tmp_path)
    session.connect()
    session.close()

    session.keep_open()

    assert connector.connection.detached == 0


def test_page_fails_after_keep_open(tmp_path: Path) -> None:
    session, _, _ = make_session(tmp_path)
    session.connect()
    session.keep_open()

    with pytest.raises(RuntimeError):
        session.page()


def test_keep_open_removes_port_even_if_detach_fails(tmp_path: Path) -> None:
    session, launcher, connector = make_session(tmp_path)
    session.connect()

    def fail() -> None:
        raise RuntimeError("no suelta")

    connector.connection.detach = fail  # type: ignore[method-assign]

    with pytest.raises(RuntimeError, match="no suelta"):
        session.keep_open()

    assert not port_file(tmp_path).exists()
    assert not launcher.processes[0].terminated


def test_chrome_session_is_a_keep_open_session(tmp_path: Path) -> None:
    assert isinstance(make_session(tmp_path)[0], KeepOpenSession)


def test_first_login_opens_visible_chrome_without_port(tmp_path: Path) -> None:
    session, launcher, connector = make_session(tmp_path)

    session.first_login()

    assert launcher.calls == [[f"--user-data-dir={tmp_path / 'profile'}"]]
    assert launcher.processes[0].waited
    assert connector.ports == []
    assert not (tmp_path / "data").exists()


def test_page_requires_connection(tmp_path: Path) -> None:
    session, _, _ = make_session(tmp_path)

    with pytest.raises(RuntimeError, match="La sesión de Chrome no está conectada."):
        session.page()


def test_page_returns_the_connection_page(tmp_path: Path) -> None:
    session, _, connector = make_session(tmp_path)
    session.connect()

    assert session.page() is connector.connection.fake_page


def test_page_fails_after_close(tmp_path: Path) -> None:
    session, _, _ = make_session(tmp_path)
    session.connect()
    session.close()

    with pytest.raises(RuntimeError, match="La sesión de Chrome no está conectada."):
        session.page()


@pytest.mark.parametrize("missing", ["profile_dir", "data_dir"])
def test_paths_are_required(tmp_path: Path, missing: str) -> None:
    paths = {"profile_dir": tmp_path / "profile", "data_dir": tmp_path / "data"}
    del paths[missing]

    with pytest.raises(TypeError):
        ChromeSession(  # type: ignore[call-arg]
            launcher=FakeLauncher(),
            connector=FakeConnector(),
            find_port=lambda: 9222,
            port_is_free=lambda port: True,
            **paths,
        )


def test_event_loop_error_is_not_retried(tmp_path: Path) -> None:
    cause = ChromeSessionError("event_loop")
    launcher = FakeLauncher()
    connector = FakeConnector(error=cause)
    session, _, _ = make_session(tmp_path, launcher=launcher, connector=connector)
    waits: list[float] = []
    session._wait = waits.append  # type: ignore[attr-defined]

    with pytest.raises(ChromeSessionError) as error:
        session.connect()

    assert error.value is cause
    assert error.value.reason == "event_loop"
    assert connector.ports == [9222]
    assert len(launcher.calls) == 1
    assert waits == []
    assert all(process.poll() is not None for process in launcher.processes)
    assert not port_file(tmp_path).exists()


def test_event_loop_message_differs_from_cdp_failed() -> None:
    event_loop = str(ChromeSessionError("event_loop"))

    assert event_loop != str(ChromeSessionError("cdp_failed"))
    assert "/" not in event_loop


def test_cdp_failure_still_gives_cdp_failed(tmp_path: Path) -> None:
    connector = FakeConnector(error=ConnectionError("rechazada"))
    session, launcher, _ = make_session(tmp_path, connector=connector)

    with pytest.raises(ChromeSessionError) as error:
        session.connect()

    assert error.value.reason == "cdp_failed"
    assert len(connector.ports) > 1
    assert all(process.poll() is not None for process in launcher.processes)
    assert not port_file(tmp_path).exists()
