"""Hostile URL suite: internal IPs, metadata, redirects, oversized bodies."""

from __future__ import annotations

from app.documents.ssrf import safe_fetch, validate_and_resolve
from app.services.web_extract import is_safe_url


def test_block_loopback():
    ok, _ = is_safe_url("http://127.0.0.1/secret")
    assert not ok


def test_block_private_rfc1918():
    for url in ("http://10.0.0.1/", "http://192.168.1.1/", "http://172.16.0.1/"):
        target, reason = validate_and_resolve(url)
        assert target is None
        assert "routable" in reason.lower() or "not" in reason.lower()


def test_block_link_local_metadata():
    target, _ = validate_and_resolve("http://169.254.169.254/latest/meta-data")
    assert target is None
    ok, _ = is_safe_url("http://metadata.google.internal/")
    assert not ok


def test_block_file_and_ftp():
    assert is_safe_url("ftp://example.com/")[0] is False
    assert is_safe_url("file:///etc/passwd")[0] is False


def test_redirect_to_localhost_blocked(monkeypatch):
    calls = {"n": 0}

    class FakeResp:
        def __init__(self, status_code, headers=None, content=b""):
            self.status_code = status_code
            self.headers = headers or {}
            self.content = content

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url):
            calls["n"] += 1
            if calls["n"] == 1:
                return FakeResp(302, {"location": "http://127.0.0.1/admin"})
            return FakeResp(200, {"content-type": "text/html"}, b"<html></html>")

    monkeypatch.setattr("httpx.Client", FakeClient)
    # First hop must be a public host; we simulate example.com resolving publicly
    def fake_resolve(url):
        from app.documents.ssrf import ResolvedTarget
        from urllib.parse import urlparse

        p = urlparse(url)
        host = (p.hostname or "").lower()
        if host in {"127.0.0.1", "localhost"} or host.startswith("127."):
            return None, "Resolved address is not publicly routable"
        return (
            ResolvedTarget(url=url, hostname=host or "example.com", ip="93.184.216.34", port=80, scheme="http"),
            "ok",
        )

    monkeypatch.setattr("app.documents.ssrf.validate_and_resolve", fake_resolve)
    body, code, warning = safe_fetch("http://example.com/start")
    assert body is None
    assert code in {"ssrf_blocked", "redirect_error"} or "routable" in (warning or "").lower()


def test_oversized_body(monkeypatch):
    from app.config import get_settings

    settings = get_settings()
    big = b"x" * (settings.max_page_bytes + 10)

    class FakeResp:
        status_code = 200
        headers = {"content-type": "text/html"}
        content = big

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url):
            return FakeResp()

    def fake_resolve(url):
        from app.documents.ssrf import ResolvedTarget

        return ResolvedTarget(url=url, hostname="example.com", ip="93.184.216.34", port=80, scheme="http"), "ok"

    monkeypatch.setattr("httpx.Client", FakeClient)
    monkeypatch.setattr("app.documents.ssrf.validate_and_resolve", fake_resolve)
    body, code, warning = safe_fetch("http://example.com/big")
    assert body is None
    assert code == "too_large"
