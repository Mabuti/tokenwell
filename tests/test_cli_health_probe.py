import http.client

import pytest

import tokenwell.cli as cli


class Response:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


def test_health_probe_bypasses_environment_proxy(monkeypatch):
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    seen = {}

    class Opener:
        def open(self, url, timeout):
            seen["url"] = url
            seen["timeout"] = timeout
            return Response(b'{"status":"ok","version":"1.2.3"}')

    def build_opener(*handlers):
        seen["handlers"] = handlers
        return Opener()

    monkeypatch.setattr(cli.urllib.request, "build_opener", build_opener)
    assert cli._running_version("127.0.0.1", 4317) == "1.2.3"
    assert isinstance(seen["handlers"][0], cli.urllib.request.ProxyHandler)
    assert seen["handlers"][0].proxies == {}
    assert seen["url"] == "http://127.0.0.1:4317/health"


@pytest.mark.parametrize("payload", [b"not json", b"\xff", b"[]", b"null", b'"ok"'])
def test_bad_health_bodies_mean_no_daemon(monkeypatch, payload):
    monkeypatch.setattr(cli, "_loopback_urlopen", lambda *a, **k: Response(payload))
    assert cli._probe_health("127.0.0.1", 4317) is False
    assert cli._running_version("127.0.0.1", 4317) is None


@pytest.mark.parametrize("exc", [
    http.client.HTTPException("bad protocol"),
    UnicodeDecodeError("utf-8", b"x", 0, 1, "bad"),
    ValueError("bad value"),
    OSError("socket error"),
])
def test_health_transport_and_decode_errors_mean_no_daemon(monkeypatch, exc):
    def fail(*args, **kwargs):
        raise exc

    monkeypatch.setattr(cli, "_loopback_urlopen", fail)
    assert cli._probe_health("127.0.0.1", 4317) is False
    assert cli._running_version("127.0.0.1", 4317) is None


def test_health_without_version_means_no_daemon(monkeypatch):
    monkeypatch.setattr(cli, "_loopback_urlopen", lambda *a, **k: Response(b'{"status":"ok"}'))
    assert cli._running_version("127.0.0.1", 4317) is None
    assert cli._probe_health("127.0.0.1", 4317) is False


def test_health_with_non_ok_status_means_no_daemon(monkeypatch):
    monkeypatch.setattr(cli, "_loopback_urlopen", lambda *a, **k: Response(b'{"status":"starting","version":"1.2.3"}'))
    assert cli._running_version("127.0.0.1", 4317) is None
    assert cli._probe_health("127.0.0.1", 4317) is False


def test_loopback_credential_calls_bypass_proxy_environment(monkeypatch):
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    seen = []

    class Opener:
        def open(self, request, timeout):
            seen.append(request.full_url if hasattr(request, "full_url") else request)
            url = seen[-1]
            payload = b'{"token":"local-token"}' if "token" in url else b'{}'
            return Response(payload)

    monkeypatch.setattr(cli.urllib.request, "build_opener",
                        lambda *handlers: (seen.append(handlers[0]) or Opener()))
    assert cli._fetch_placeholder_token("127.0.0.1", 4317) == "local-token"
    assert cli._fetch_session_token("127.0.0.1", 4317, "profile") == "local-token"
    assert isinstance(seen[0], cli.urllib.request.ProxyHandler)
    assert seen[0].proxies == {}
    assert any("/api/session-token" in str(url) for url in seen)
