import httpx
import pytest

from worker import model


def capture(monkeypatch, status=200, body=None):
    sent = []

    def post(url, **kwargs):
        sent.append((url, kwargs))
        answer = body or {"choices": [{"message": {"content": "hi"}}]}
        return httpx.Response(status, json=answer, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    return sent


def test_a_gemini_key_sends_requests_to_google(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("GEMINI_MODEL", "")
    sent = capture(monkeypatch)
    assert model.complete("hello", provider={"require_parameters": True}) == "hi"
    [(url, kwargs)] = sent
    assert url.startswith("https://generativelanguage.googleapis.com/")
    assert kwargs["headers"]["Authorization"] == "Bearer g-key"
    assert kwargs["json"]["model"] == "gemini-3.8-flash"
    assert "provider" not in kwargs["json"]


def test_without_a_gemini_key_requests_go_to_openrouter(monkeypatch):
    sent = capture(monkeypatch)
    model.complete("hello")
    assert sent[0][0].startswith("https://openrouter.ai/")


@pytest.mark.parametrize(
    "status, message",
    [(429, "quota exceeded"), (400, "API key not valid. Please pass a valid API key.")],
)
def test_google_errors_that_can_be_fixed_later_wait(monkeypatch, status, message):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    capture(monkeypatch, status, [{"error": {"code": status, "message": message}}])
    with pytest.raises(model.ModelUnavailable):
        model.complete("hello")


def test_a_rejected_google_request_fails(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    capture(monkeypatch, 400, [{"error": {"code": 400, "message": "bad image"}}])
    with pytest.raises(RuntimeError, match="bad image"):
        model.complete("hello")


def answer_by_model(monkeypatch, answers):
    asked = []

    def post(url, **kwargs):
        name = kwargs["json"]["model"]
        asked.append(name)
        status, text = answers[name]
        body = (
            {"choices": [{"message": {"content": text}}]}
            if status == 200
            else [{"error": {"code": status, "message": text}}]
        )
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))

    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("GEMINI_MODEL", "")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "")
    monkeypatch.setattr(httpx, "post", post)
    return asked


@pytest.mark.parametrize("status", [503, 429, 400])
def test_flash_lite_answers_when_flash_fails(monkeypatch, status):
    asked = answer_by_model(
        monkeypatch,
        {"gemini-3.8-flash": (status, "nope"), "gemini-3.5-flash-lite": (200, "hi")},
    )
    assert model.complete("hello") == "hi"
    assert asked == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_when_both_models_fail_the_error_names_both(monkeypatch):
    answer_by_model(
        monkeypatch,
        {"gemini-3.8-flash": (503, "busy"), "gemini-3.5-flash-lite": (400, "bad image")},
    )
    with pytest.raises(model.ModelUnavailable) as failure:
        model.complete("hello")
    for part in ["gemini-3.8-flash", "busy", "gemini-3.5-flash-lite", "bad image"]:
        assert part in str(failure.value)


def test_flash_gets_60_seconds_and_flash_lite_180(monkeypatch):
    answer_by_model(
        monkeypatch,
        {"gemini-3.8-flash": (503, "busy"), "gemini-3.5-flash-lite": (200, "hi")},
    )
    fake, waits = httpx.post, []

    def post(url, **kwargs):
        waits.append(kwargs["timeout"])
        return fake(url, **kwargs)

    monkeypatch.setattr(httpx, "post", post)
    model.complete("hello")
    assert waits == [60, 180]
