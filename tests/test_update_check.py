"""The opt-in update check (D43): the tag, the comparison, the release page guard, the schedule, the stored answers,
the request to GitHub and the settings API. Every answer comes from a fake fetcher: no test reaches the network."""

# The fixtures of test_app.py are imported, and every test names them as its arguments
# ruff: noqa: F811

import itertools
import json
import logging
import socket
import ssl
import threading
import time
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from test_app import AUTH, PASSWORD, csrf_of, env, login  # noqa: F401

import app

# requests' own send, kept before conftest's guard replaces it for each test
REAL_SEND = app.requests.adapters.HTTPAdapter.send
RELEASES = "https://github.com/LunaCreatoris/Moonie-Redirect/releases/"
LATEST_PAGE = RELEASES + "latest"


class Fetcher:
    """A fake GitHub: answers `status` and `body`, or raises `error`, and keeps every call it was given."""

    def __init__(self, status: int = 200, body: object = None, error: BaseException | None = None) -> None:
        self.status, self.error = status, error
        self.body = body if isinstance(body, bytes) else json.dumps(body or {}).encode()
        self.calls: list[tuple] = []

    def release(self, tag: str, url: str | None = None) -> None:
        self.status, self.error = 200, None
        self.body = json.dumps({"tag_name": tag, "html_url": url or RELEASES + "tag/" + tag}).encode()

    def __call__(self, url, headers, timeout, limit):
        self.calls.append((url, dict(headers), timeout, limit))
        if self.error is not None:
            raise self.error
        return self.status, self.body


class Clock:
    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


# --- Tags, comparison, release page -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tag", "parsed"),
    [
        ("v10.0.1", (10, 0, 1)),
        ("10.0.1", (10, 0, 1)),
        ("v0.0.0", (0, 0, 0)),
        ("v1.20.300", (1, 20, 300)),
    ],
)
def test_a_tag_reads_as_three_numbers(tag, parsed):
    assert app.release_version(tag) == parsed


@pytest.mark.parametrize(
    "tag",
    [
        None,
        10,
        "",
        "v10",
        "v10.0",
        "v10.0.1-rc1",
        "192.0.2.4",
        "V10.0.1",
        " v10.0.1",
        "v10.0.1\n",
        "v\u0661.\u0662.\u0663",
        "v1.x.3",
        "v" + "9" * 20 + ".0.0",
    ],
)
def test_anything_else_is_no_version(tag):
    assert app.release_version(tag) is None


def test_versions_compare_as_numbers_not_text():
    assert app.release_version("v10.0.0") > app.release_version("v9.9.9")
    assert app.release_version("v10.0.10") > app.release_version("v10.0.9")
    assert app.release_version("v10.0.0") == app.release_version("10.0.0")


@pytest.mark.parametrize(
    "url",
    [
        RELEASES + "tag/v10.1.0",
        RELEASES + "tag/1.2.3",
        RELEASES + "tag/v1.2.3",
        RELEASES + "tag/v123456789.0.999999999",
    ],
)
def test_the_exact_tag_page_of_the_repository_is_kept(url):
    assert app.release_page(url) == url


@pytest.mark.parametrize(
    "url",
    [
        None,
        42,
        "",
        "https://github.com/LunaCreatoris/Moonie-Redirect/releases",
        "https://github.com/someone-else/Moonie-Redirect/releases/tag/v10.1.0",
        "http://github.com/LunaCreatoris/Moonie-Redirect/releases/tag/v10.1.0",
        "https://github.com.evil.test/LunaCreatoris/Moonie-Redirect/releases/",
        "https://github.com/LunaCreatoris/Moonie-Redirect/releases/../../../evil",
        # The browser resolves an encoded dot segment as `..`: it would leave the repository's releases
        RELEASES + "%2e%2e/%2e%2e/%2e%2e/evil/repo",
        RELEASES + "%2E%2E/%2E%2E/%2E%2E/evil/repo",
        RELEASES + ".%2e/.%2e/.%2e/evil/repo",
        RELEASES + "tag%2fv1",
        "https://github.com/LunaCreatoris/Moonie-Redirect/releases/tag/v1 0",
        "https://github.com/LunaCreatoris/Moonie-Redirect/releases/tag/\u202ev1",
        "javascript:alert(1)//https://github.com/LunaCreatoris/Moonie-Redirect/releases/",
        RELEASES + "x" * 3000,
        # Only the exact tag page of a vX.Y.Z or X.Y.Z tag (D43, contract amended 2026-12-17)
        RELEASES + "latest",
        RELEASES + "tag/",
        RELEASES + "tag/v1.2",
        RELEASES + "tag/v192.0.2.4",
        RELEASES + "tag/v1.2.3-rc1",
        RELEASES + "tag/V1.2.3",
        RELEASES + "tag/vv1.2.3",
        RELEASES + "tag/v1234567890.0.0",
        RELEASES + "tag/v1.2.\u0663",  # an Arabic-Indic digit
        RELEASES + "tag/v1.2.\uff13",  # a fullwidth digit
        RELEASES + "tag/v1.2.3/",
        RELEASES + "tag/v1.2.3?x=1",
        RELEASES + "tag/v1.2.3#top",
        RELEASES + "tag/v1.2.3;x",
        RELEASES + "tag/v1.2.3%2F",
        RELEASES + "tag/v1.2.3%00",
        RELEASES + "tag/%761.2.3",
        RELEASES + "tag/./v1.2.3",
        RELEASES + "tag/../tag/v1.2.3",
        RELEASES + "tag//v1.2.3",
        RELEASES + "%2e%2e/releases/tag/v1.2.3",
        RELEASES + "download/v1.2.3/evil.zip",
        RELEASES + "tag/v1.2.3\n",
        "https://github.com//LunaCreatoris/Moonie-Redirect/releases/tag/v1.2.3",
        "https://user@github.com/LunaCreatoris/Moonie-Redirect/releases/tag/v1.2.3",
        "https://github.com@evil.test/LunaCreatoris/Moonie-Redirect/releases/tag/v1.2.3",
        "https://GitHub.com/LunaCreatoris/Moonie-Redirect/releases/tag/v1.2.3",
        "https://github.com:443/LunaCreatoris/Moonie-Redirect/releases/tag/v1.2.3",
        "https://evil.test/LunaCreatoris/Moonie-Redirect/releases/tag/v1.2.3",
        " " + RELEASES + "tag/v1.2.3",
    ],
)
def test_any_other_page_falls_back_to_the_latest_release(url):
    assert app.release_page(url) == LATEST_PAGE


# --- What an answer of GitHub means -----------------------------------------------------------------------------------


def body(**fields) -> bytes:
    return json.dumps(fields).encode()


def test_a_newer_release_is_an_update_with_its_page():
    answer = app.release_result(200, body(tag_name="v10.1.0", html_url=RELEASES + "tag/v10.1.0"), "10.0.0")
    assert answer == {"result": "update", "version": "10.1.0", "url": RELEASES + "tag/v10.1.0"}


def test_a_newer_release_with_a_foreign_page_links_the_latest_release():
    answer = app.release_result(200, body(tag_name="11.0.0", html_url="https://evil.test/"), "10.0.0")
    assert answer == {"result": "update", "version": "11.0.0", "url": LATEST_PAGE}


@pytest.mark.parametrize("tag", ["v10.0.0", "10.0.0", "v9.9.9", "v0.1.0"])
def test_the_same_or_an_older_release_is_the_latest(tag):
    assert app.release_result(200, body(tag_name=tag), "10.0.0") == {"result": "latest", "version": None, "url": None}


def test_no_release_published_is_the_latest():
    assert app.release_result(404, b'{"message": "Not Found"}', "10.0.0")["result"] == "latest"


@pytest.mark.parametrize(
    ("status", "answer"),
    [
        (403, body(message="API rate limit exceeded")),
        (429, b""),
        (500, b""),
        (301, b""),
        (200, b"not json"),
        (200, b"\xff\xfe"),
        (200, b"[1, 2]"),
        (200, b"[" * 100_000),
        (200, body(tag_name="nightly")),
        (200, body(name="v10.1.0")),
        (200, body(tag_name=["v10.1.0"])),
    ],
)
def test_every_other_answer_is_a_failure(status, answer):
    assert app.release_result(status, answer, "10.0.0") == {"result": "failed", "version": None, "url": None}


# --- The schedule -----------------------------------------------------------------------------------------------------

DAY = 24 * 3600


@pytest.mark.parametrize(
    ("asked", "enabled", "last", "now", "checked", "due"),
    [
        (False, False, None, 0, False, False),  # never before the question is answered
        (False, True, None, 0, False, False),
        (True, False, None, 0, False, False),  # never while off
        (True, True, None, 0, False, True),  # on, never checked
        (True, True, 1000, 1000, False, True),  # once at launch, whenever the last check was
        (True, True, 1000, 1000 + DAY - 1, True, False),  # at most once a day while the app runs
        (True, True, 1000, 1000 + DAY, True, True),
        (True, True, 1000, 500, True, True),  # a clock set back does not stop the check for good
        (True, False, 1000, 1000 + 10 * DAY, True, False),
        # A stored time that is no finite number counts as due, like a clock set back
        (True, True, float("nan"), 1000, True, True),
        (True, True, float("inf"), 1000, True, True),
        (True, True, float("-inf"), 1000, True, True),
    ],
)
def test_the_check_is_due(asked, enabled, last, now, checked, due):
    assert app.update_due(asked, enabled, last, now, checked) is due


# --- The stored answers and the checks --------------------------------------------------------------------------------


@pytest.fixture
def store(tmp_path):
    return app.Store(tmp_path / "redirect.db")


def checker(store, fetcher, clock=None, current="10.0.0"):
    return app.UpdateCheck(store, fetcher, clock=clock or Clock(), current=current)


def test_a_fresh_install_has_not_asked_and_does_not_check(store):
    fetcher = Fetcher()
    updates = checker(store, fetcher)
    assert updates.answer() == {"asked": False, "enabled": False, "current": "10.0.0", "available": None}
    assert updates.tick() is False
    assert fetcher.calls == []


def test_the_answers_are_stored_in_the_settings(store, tmp_path):
    updates = checker(store, Fetcher())
    assert updates.choose(True)["enabled"] is True
    again = checker(app.Store(tmp_path / "redirect.db"), Fetcher())
    assert again.answer()["asked"] is True and again.answer()["enabled"] is True
    assert again.choose(False) == {"asked": True, "enabled": False, "current": "10.0.0", "available": None}
    assert store.setting(app.UPDATE_ASKED) == "1"
    assert store.setting(app.UPDATE_ENABLED) == "0"


def test_the_request_names_the_version_and_nothing_else(store):
    fetcher = Fetcher()
    fetcher.release("v10.1.0")
    checker(store, fetcher).check()
    assert fetcher.calls == [
        (
            "https://api.github.com/repos/LunaCreatoris/Moonie-Redirect/releases/latest",
            {
                "Accept": "application/vnd.github+json",
                "User-Agent": "Moonie-Redirect/10.0.0",
                "Accept-Language": "en",
            },
            10.0,
            app.UPDATE_MAX_BYTES,
        )
    ]
    ((_, sent, _, _),) = fetcher.calls
    assert set(sent) == {"Accept", "User-Agent", "Accept-Language"}


@pytest.mark.parametrize("stored", ["nan", "inf", "-inf", "NaN", "Infinity", "1e400", "soon", ""])
def test_a_stored_time_that_is_no_finite_number_makes_the_check_due(store, stored):
    fetcher, clock = Fetcher(), Clock()
    fetcher.release("v10.0.0")
    updates = checker(store, fetcher, clock)
    updates.choose(True)
    updates.checked_this_run = True
    store.set_setting(app.UPDATE_LAST, stored)
    assert updates.due() is True


def test_a_check_on_schedule_runs_at_launch_then_once_a_day(store):
    fetcher, clock = Fetcher(), Clock()
    fetcher.release("v10.0.0")
    updates = checker(store, fetcher, clock)
    updates.choose(True)
    assert updates.tick() is True
    assert updates.tick() is False
    clock.now += DAY - 1
    assert updates.tick() is False
    clock.now += 1
    assert updates.tick() is True
    assert len(fetcher.calls) == 2
    # The app starts again: a check at launch, whatever the last one
    assert checker(store, fetcher, clock).tick() is True


def test_a_found_update_is_kept_until_a_newer_check_says_otherwise(store):
    fetcher = Fetcher()
    fetcher.release("v10.2.0")
    updates = checker(store, fetcher)
    updates.choose(True)
    assert updates.check() == {"result": "update", "version": "10.2.0", "url": RELEASES + "tag/v10.2.0"}
    assert updates.answer()["available"] == {"version": "10.2.0", "url": RELEASES + "tag/v10.2.0"}
    # A failure keeps what was found
    fetcher.error = app.requests.ConnectionError("offline")
    assert updates.check()["result"] == "failed"
    assert updates.answer()["available"]["version"] == "10.2.0"
    # A release taken back: nothing newer any more
    fetcher.release("v10.0.0")
    assert updates.check()["result"] == "latest"
    assert updates.answer()["available"] is None


def test_an_update_found_before_the_app_was_upgraded_is_no_longer_shown(store):
    fetcher = Fetcher()
    fetcher.release("v10.2.0")
    checker(store, fetcher).check()
    assert checker(store, fetcher, current="10.2.0").answer()["available"] is None
    assert checker(store, fetcher, current="10.1.9").answer()["available"]["version"] == "10.2.0"


def test_a_stored_finding_edited_by_hand_is_checked_again(store):
    store.set_setting(app.UPDATE_FOUND, json.dumps({"version": "99.0.0", "url": "https://evil.test/"}))
    assert checker(store, Fetcher()).answer()["available"] == {"version": "99.0.0", "url": LATEST_PAGE}
    # The exact tag page rule holds on the way back too
    for url in (RELEASES + "tag/v99.0.0/../../../evil", RELEASES + "latest", RELEASES + "tag/V99.0.0"):
        store.set_setting(app.UPDATE_FOUND, json.dumps({"version": "99.0.0", "url": url}))
        assert checker(store, Fetcher()).answer()["available"] == {"version": "99.0.0", "url": LATEST_PAGE}
    store.set_setting(app.UPDATE_FOUND, json.dumps({"version": "99.0.0", "url": RELEASES + "tag/99.0.0"}))
    assert checker(store, Fetcher()).answer()["available"] == {"version": "99.0.0", "url": RELEASES + "tag/99.0.0"}
    for broken in ("not json", "[]", json.dumps({"version": "soon"}), json.dumps({"version": 5})):
        store.set_setting(app.UPDATE_FOUND, broken)
        assert checker(store, Fetcher()).answer()["available"] is None


def test_the_manual_check_runs_whatever_the_switch_says(store):
    fetcher = Fetcher()
    fetcher.release("v10.0.0")
    updates = checker(store, fetcher)
    assert updates.check()["result"] == "latest"
    assert len(fetcher.calls) == 1
    # It does not answer the first-run question
    assert updates.answer()["asked"] is False


@pytest.mark.parametrize(
    "error",
    [
        app.requests.Timeout("slow"),
        app.requests.ConnectionError("offline"),
        app.UpdateFetchError("too large"),
        RuntimeError("anything"),
    ],
)
def test_a_failed_check_is_logged_and_says_failed(store, caplog, error):
    updates = checker(store, Fetcher(error=error))
    updates.choose(True)
    with caplog.at_level(logging.WARNING, logger="moonie-redirect"):
        assert updates.tick() is True
    assert updates.check() == {"result": "failed", "version": None, "url": None}
    assert "update check failed" in caplog.text
    # Tried again only a day later
    assert updates.tick() is False


def test_a_check_already_running_makes_check_now_fail_at_once(store, caplog):
    fetcher = Fetcher()
    fetcher.release("v99.0.0")
    updates = checker(store, fetcher)
    with updates._lock:  # a check stuck on a slow answer
        started = time.monotonic()
        with caplog.at_level(logging.WARNING, logger="moonie-redirect"):
            assert updates.check() == {"result": "failed", "version": None, "url": None}
        assert time.monotonic() - started < 2.0
    assert fetcher.calls == []
    assert "update check failed" in caplog.text
    # Nothing was stored: the next scheduled check still runs
    assert updates.checked_this_run is False


def test_the_thread_checks_once_started_and_stops(store):
    fetcher = Fetcher()
    fetcher.release("v10.0.0")
    updates = checker(store, fetcher)
    updates.choose(True)
    updates.start()
    try:
        for _ in range(200):
            if fetcher.calls:
                break
            app.threading.Event().wait(0.01)
    finally:
        updates.stop()
    assert len(fetcher.calls) == 1


# --- The real fetcher, with a fake session ----------------------------------------------------------------------------


class FakeAnswer:
    def __init__(self, status: int, chunks: list[bytes], headers: dict | None = None) -> None:
        self.status_code, self.chunks, self.headers = status, chunks, headers or {}
        self.read = False

    def iter_content(self, size):
        self.read = True
        yield from self.chunks

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class FakeSession:
    made: list["FakeSession"] = []
    answer = FakeAnswer(200, [b"{}"])

    def __init__(self) -> None:
        self.headers = {"User-Agent": "python-requests", "Accept": "*/*", "Accept-Encoding": "gzip"}
        self.trust_env = True
        self.got: list[tuple] = []
        FakeSession.made.append(self)

    def mount(self, prefix, adapter):
        pass

    def get(self, url, **kwargs):
        self.got.append((url, kwargs, dict(self.headers), self.trust_env))
        return FakeSession.answer

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


@pytest.fixture
def session(monkeypatch):
    FakeSession.made = []
    monkeypatch.setattr(app.requests, "Session", FakeSession)
    return FakeSession


def test_the_fetcher_sends_only_the_given_headers_and_follows_no_redirect(session):
    session.answer = FakeAnswer(302, [b""])
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Moonie-Redirect/10.0.0", "Accept-Language": "en"}
    assert app.github_fetch(app.UPDATE_API, headers, 10.0, 100) == (302, b"")
    (made,) = session.made
    ((url, kwargs, sent, trust_env),) = made.got
    assert url == app.UPDATE_API
    assert sent == headers  # no cookie, no token, no default header of requests
    assert trust_env is False  # no proxy or .netrc credentials from the environment
    assert kwargs["allow_redirects"] is False
    assert kwargs["timeout"] == 10.0
    assert kwargs["stream"] is True


def test_the_fetcher_caps_the_answer(session):
    session.answer = FakeAnswer(200, [b"a" * 60, b"b" * 60])
    with pytest.raises(app.UpdateFetchError):
        app.github_fetch(app.UPDATE_API, {}, 10.0, 100)
    session.answer = FakeAnswer(200, [b"a" * 60, b"b" * 40])
    assert app.github_fetch(app.UPDATE_API, {}, 10.0, 100) == (200, b"a" * 60 + b"b" * 40)


@pytest.mark.parametrize("length", ["101", " 101 ", "99999999999999999999"])
def test_the_fetcher_refuses_a_declared_length_over_its_cap_before_reading(session, length):
    session.answer = FakeAnswer(200, [b"a" * 10], {"Content-Length": length})
    with pytest.raises(app.UpdateFetchError):
        app.github_fetch(app.UPDATE_API, {}, 10.0, 100)
    assert session.answer.read is False


@pytest.mark.parametrize("length", ["100", "", "abc", "-5"])
def test_the_fetcher_reads_an_answer_whose_declared_length_is_within_its_cap_or_unusable(session, length):
    session.answer = FakeAnswer(200, [b"a" * 10], {"Content-Length": length})
    assert app.github_fetch(app.UPDATE_API, {}, 10.0, 100) == (200, b"a" * 10)


def test_the_fetcher_gives_up_past_its_time(session, monkeypatch):
    ticks = itertools.chain([0.0, 4.0, 11.0], itertools.repeat(20.0))
    monkeypatch.setattr(app.time, "monotonic", lambda: next(ticks))
    session.answer = FakeAnswer(200, [b"a", b"b", b"c"])
    with pytest.raises(app.UpdateFetchError):
        app.github_fetch(app.UPDATE_API, {}, 10.0, 100)


# --- The real fetcher, against a real server that answers slowly -----------------------------------------------------


def loopback_certificate(folder: Path) -> Path:
    """A certificate for 127.0.0.1 that signs itself, and its key, in one PEM file."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "127.0.0.1")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    secret = key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    path = folder / "loopback.pem"
    path.write_bytes(certificate.public_bytes(pem) + secret)
    return path


class Trickler:
    """A real HTTP server on 127.0.0.1, in a thread, that answers one byte every `pause` seconds: from the first byte
    of its status line (`head=True`), or once the headers are sent whole."""

    BODY = b'{"tag_name": "v99.0.0", "x": "aaaaaaaa"}'
    ANSWER = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n%s" % (len(BODY), BODY)

    def __init__(self, pause: float, head: bool, tls: ssl.SSLContext | None) -> None:
        self.pause, self.head, self.tls = pause, head, tls
        self.stopped = threading.Event()
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.url = f"{'https' if tls else 'http'}://127.0.0.1:{self.listener.getsockname()[1]}/releases/latest"
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self) -> None:
        try:
            peer, _ = self.listener.accept()
            if self.tls:
                peer = self.tls.wrap_socket(peer, server_side=True)
        except OSError:
            return
        with peer:
            request = b""
            while b"\r\n\r\n" not in request:
                got = peer.recv(4096)
                if not got:
                    return
                request += got
            split = self.ANSWER.index(b"\r\n\r\n") + 4
            slow = self.ANSWER if self.head else self.ANSWER[split:]
            try:
                if not self.head:
                    peer.sendall(self.ANSWER[:split])
                for byte in slow:
                    if self.stopped.wait(self.pause):
                        return
                    peer.sendall(bytes([byte]))
            except OSError:
                return

    def close(self) -> None:
        self.stopped.set()
        self.listener.close()
        self.thread.join(5)


@pytest.fixture
def trickler(monkeypatch, tmp_path):
    """Lets requests reach the loopback servers made here, and still nothing else (see conftest.no_real_network)."""
    real_send = REAL_SEND
    made: list[Trickler] = []

    def loopback_only(self, request, *args, **kwargs):
        if not request.url.startswith(("http://127.0.0.1:", "https://127.0.0.1:")):
            raise AssertionError(f"a test tried a real {request.method} to {request.url}")
        return real_send(self, request, *args, **kwargs)

    monkeypatch.setattr(app.requests.adapters.HTTPAdapter, "send", loopback_only)

    def make(pause: float, head: bool, tls: bool = False) -> Trickler:
        context = None
        if tls:
            certificate = loopback_certificate(tmp_path)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(certificate)
            monkeypatch.setattr(app.requests.adapters, "DEFAULT_CA_BUNDLE_PATH", str(certificate))
        made.append(Trickler(pause, head, context))
        return made[-1]

    yield make
    for server in made:
        server.close()
    # The abandoned request ends once its server is gone: wait for it, so that the next test may fetch
    assert app.update_fetch_slot.acquire(timeout=10)
    app.update_fetch_slot.release()


@pytest.mark.parametrize("head", [True, False], ids=["slow-headers", "slow-body"])
def test_the_fetcher_gives_up_at_its_deadline_on_a_slow_server(trickler, head):
    server = trickler(pause=0.2, head=head)  # 8 s at least for the whole answer
    started = time.monotonic()
    with pytest.raises(app.UpdateFetchError):
        app.github_fetch(server.url, {}, 1.0, 1000)
    assert time.monotonic() - started < 1.0 + 0.5


@pytest.mark.parametrize("tls", [False, True], ids=["http", "https"])
@pytest.mark.parametrize("head", [True, False], ids=["slow-headers", "slow-body"])
def test_an_abandoned_fetch_frees_its_slot_while_the_server_still_trickles(trickler, head, tls):
    server = trickler(pause=0.2, head=head, tls=tls)
    with pytest.raises(app.UpdateFetchError):
        app.github_fetch(server.url, {}, 1.0, 1000)
    # Its connection is closed at the deadline: the worker ends now, not once the peer stops sending
    assert app.update_fetch_slot.acquire(timeout=0.5)
    app.update_fetch_slot.release()
    assert server.thread.is_alive() and not server.stopped.is_set()


def test_a_second_fetch_does_not_wait_for_an_abandoned_one():
    # An abandoned worker that cannot be cut loose still holds the slot: no second request piles up behind it
    assert app.update_fetch_slot.acquire(blocking=False)
    try:
        started = time.monotonic()
        with pytest.raises(app.UpdateFetchError):
            app.github_fetch(app.UPDATE_API, {}, 5.0, 1000)
        assert time.monotonic() - started < 0.5
    finally:
        app.update_fetch_slot.release()


@pytest.mark.parametrize("tls", [False, True], ids=["http", "https"])
def test_the_fetcher_reads_a_fast_server_whole(trickler, tls):
    server = trickler(pause=0.0, head=True, tls=tls)
    status, answer = app.github_fetch(server.url, {}, 5.0, 1000)
    assert status == 200
    assert json.loads(answer)["tag_name"] == "v99.0.0"


# --- The settings API -------------------------------------------------------------------------------------------------


@pytest.fixture
def fetcher():
    found = Fetcher()
    found.release("v99.0.0")
    return found


@pytest.fixture
def flask_app(env, fetcher):
    return app.create_app(env, update_fetcher=fetcher)


@pytest.fixture
def send(flask_app):
    client = flask_app.test_client()
    csrf = login(client)

    def call(method, path, **kwargs):
        headers = {"X-CSRF-Token": csrf, "Sec-Fetch-Site": "same-origin"}
        return client.open(path, method=method, headers=headers, **kwargs)

    return call


def test_the_api_says_the_state(send):
    answer = send("GET", "/api/settings/updates")
    assert answer.status_code == 200
    assert answer.get_json() == {"asked": False, "enabled": False, "current": app.VERSION, "available": None}


def test_the_api_stores_the_answer(send, flask_app, fetcher):
    answer = send("PUT", "/api/settings/updates", json={"enabled": True})
    assert answer.status_code == 200
    assert answer.get_json()["asked"] is True and answer.get_json()["enabled"] is True
    assert send("PUT", "/api/settings/updates", json={"enabled": False}).get_json()["enabled"] is False
    # Storing the answer never calls GitHub by itself: the thread does, when it runs
    assert fetcher.calls == []


@pytest.mark.parametrize("payload", [{}, {"enabled": "yes"}, {"enabled": 1}, {"enabled": None}, [True]])
def test_the_api_refuses_anything_but_a_boolean(send, payload):
    answer = send("PUT", "/api/settings/updates", json=payload)
    assert answer.status_code == 400


def test_check_now_says_the_result_and_the_state(send, fetcher):
    answer = send("POST", "/api/settings/updates/check", json={})
    assert answer.status_code == 200
    said = answer.get_json()
    assert said["result"] == "update" and said["version"] == "99.0.0"
    assert said["url"] == RELEASES + "tag/v99.0.0"
    assert said["updates"]["available"] == {"version": "99.0.0", "url": RELEASES + "tag/v99.0.0"}
    fetcher.error = app.requests.Timeout("slow")
    assert send("POST", "/api/settings/updates/check", json={}).get_json()["result"] == "failed"
    fetcher.error = None
    fetcher.release(f"v{app.VERSION}")
    assert send("POST", "/api/settings/updates/check", json={}).get_json()["result"] == "latest"


def test_the_api_is_the_admin_session_only(flask_app, fetcher):
    client = flask_app.test_client()
    assert client.get("/api/settings/updates").status_code == 401
    assert client.get("/api/settings/updates", headers=AUTH).status_code == 403
    assert client.post("/api/settings/updates/check", headers=AUTH).status_code == 403
    login(client)
    # A change through the session needs its CSRF token
    assert client.put("/api/settings/updates", json={"enabled": True}).status_code == 403
    assert client.post("/api/settings/updates/check", json={}).status_code == 403
    assert fetcher.calls == []


def test_no_page_and_no_redirect_runs_a_check(flask_app, fetcher):
    client = flask_app.test_client()
    login(client)
    send_csrf = csrf_of(client, "/admin/links")
    client.put(
        "/api/settings/updates",
        json={"enabled": True},
        headers={"X-CSRF-Token": send_csrf, "Sec-Fetch-Site": "same-origin"},
    )
    for path in ("/admin/links", "/admin/settings", "/api/status", "/api/settings/updates", "/redirect/none"):
        client.get(path)
    assert fetcher.calls == []


def test_the_admin_frame_holds_the_update_line_hidden(flask_app):
    client = flask_app.test_client()
    login(client)
    page = client.get("/admin/links").get_data(as_text=True)
    assert 'id="update"' in page
    assert 'rel="noopener noreferrer"' in page


def test_the_login_still_works_with_the_question_unanswered(flask_app):
    client = flask_app.test_client()
    response = client.post("/login", data={"password": PASSWORD, "csrf": csrf_of(client)})
    assert response.status_code == 302
