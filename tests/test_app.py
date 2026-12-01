"""Tests run fully offline: the LLM call is mocked, no API key is needed."""

import json
from pathlib import Path

import pytest
import requests

import app as app_module

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    app_module._ip_timestamps.clear()
    for var in ("GEMINI_API_KEY", "LLM_API_KEY", "LLM_PROVIDER", "LLM_MODEL"):
        monkeypatch.delenv(var, raising=False)
    yield
    app_module._ip_timestamps.clear()


@pytest.fixture
def client():
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


class FakeResp:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)


def test_home_renders_cv_and_chat(client):
    r = client.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Kamil Postaağası" in html
    assert "BV Portföy" in html and "Türkiye Wealth Fund" in html
    assert "Resume Assistant" in html
    assert "chat.js" in html


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.get_json() == {"status": "ok"}


def test_api_cv_matches_data_file(client):
    r = client.get("/api/cv")
    assert r.status_code == 200
    assert r.get_json() == json.loads((ROOT / "data" / "cv.json").read_text(encoding="utf-8"))


def test_security_headers(client):
    r = client.get("/")
    csp = r.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "unsafe-inline" not in csp
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_no_secret_reaches_browser(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "SECRET-TEST-KEY-123")
    for path in ("/", "/api/cv", "/static/chat.js", "/static/style.css"):
        assert "SECRET-TEST-KEY-123" not in client.get(path).get_data(as_text=True)


@pytest.mark.parametrize(
    "body,expected",
    [
        (None, "Invalid JSON body."),
        ({"message": ""}, "Message must be a non-empty string."),
        ({"message": 42}, "Message must be a non-empty string."),
        ({"message": "x" * 501}, "500 characters"),
        ({"message": "hi", "history": "nope"}, "History must be a list."),
        ({"message": "hi", "history": [{"role": "system", "content": "x"}]}, "History role"),
    ],
)
def test_chat_validation(client, body, expected):
    r = client.post("/api/chat", data="not json", content_type="text/plain") if body is None \
        else client.post("/api/chat", json=body)
    assert r.status_code == 400
    assert expected in r.get_json()["error"]


def test_chat_without_key_returns_503(client):
    r = client.post("/api/chat", json={"message": "hello"})
    assert r.status_code == 503
    assert "not configured" in r.get_json()["error"]


def test_chat_gemini_request_shape(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k-123")
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen.update(url=url, headers=headers, json=json)
        reply = {"content": {"parts": [{"text": "He is a fund management intern."}]}}
        return FakeResp(200, {"candidates": [reply]})

    monkeypatch.setattr(app_module.requests, "post", fake_post)
    history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    r = client.post("/api/chat", json={"message": "What does he do?", "history": history})
    assert r.status_code == 200
    assert r.get_json()["reply"] == "He is a fund management intern."
    assert "gemini-3.5-flash-lite:generateContent" in seen["url"]
    assert seen["headers"]["x-goog-api-key"] == "k-123"
    assert "key=" not in seen["url"]  # key goes in a header, not the URL
    payload = seen["json"]
    assert payload["contents"][-1] == {"role": "user", "parts": [{"text": "What does he do?"}]}
    assert payload["contents"][1]["role"] == "model"
    gen = payload["generationConfig"]
    assert "temperature" not in gen and gen["thinkingConfig"] == {"thinkingLevel": "minimal"}
    system = payload["system_instruction"]["parts"][0]["text"]
    assert "ONLY the CV" in system and "BV Portföy" in system and "not listed in the CV" in system


def test_legacy_llm_api_key_and_model_override(client, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "legacy")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash-lite")
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen.update(url=url, json=json)
        return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})

    monkeypatch.setattr(app_module.requests, "post", fake_post)
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 200
    assert "gemini-2.5-flash-lite" in seen["url"]
    assert "thinkingConfig" not in seen["json"]["generationConfig"]


def test_provider_errors_are_mapped(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(app_module.requests, "post", lambda *a, **k: FakeResp(429))
    assert client.post("/api/chat", json={"message": "a"}).status_code == 429
    monkeypatch.setattr(app_module.requests, "post", lambda *a, **k: FakeResp(403))
    r = client.post("/api/chat", json={"message": "a"})
    assert r.status_code == 502 and "k" not in r.get_json()["error"].split()

    def boom(*a, **k):
        raise requests.Timeout()

    monkeypatch.setattr(app_module.requests, "post", boom)
    assert client.post("/api/chat", json={"message": "a"}).status_code == 504


def test_rate_limit_per_ip(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(
        app_module.requests, "post",
        lambda *a, **k: FakeResp(200, {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}),
    )
    hdr = {"X-Forwarded-For": "203.0.113.7, 10.0.0.1"}
    codes = [client.post("/api/chat", json={"message": "q"}, headers=hdr).status_code for _ in range(16)]
    assert codes[:15] == [200] * 15 and codes[15] == 429
    other = client.post("/api/chat", json={"message": "q"}, headers={"X-Forwarded-For": "198.51.100.1"})
    assert other.status_code == 200


def test_frontend_uses_textcontent_not_innerhtml():
    js = (ROOT / "static" / "chat.js").read_text(encoding="utf-8")
    assert "textContent" in js and ".innerHTML" not in js and "insertAdjacentHTML" not in js


def test_env_file_is_gitignored():
    assert ".env" in (ROOT / ".gitignore").read_text().splitlines()
