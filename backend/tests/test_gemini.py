import httpx
from pydantic import BaseModel, ConfigDict

from app.ai import AIResult, gemini


class ApprovedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str


def test_gemini_uses_keyring_and_requests_json(monkeypatch):
    monkeypatch.setattr(gemini.secrets, "credential_storage_available", lambda: True)
    monkeypatch.setattr(gemini.secrets.keyring, "get_password", lambda *_: "synthetic-key")
    seen = {}

    def post(url, **kwargs):
        seen.update(url=url, **kwargs)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "candidates": [{"content": {"parts": [{"text": '{"answer":"ok"}'}]}}],
                "usageMetadata": {
                    "promptTokenCount": 3,
                    "candidatesTokenCount": 4,
                    "thoughtsTokenCount": 2,
                },
            },
        )

    monkeypatch.setattr(gemini.httpx, "post", post)
    result = gemini.GeminiProvider().complete("synthetic prompt", response_schema=ApprovedAnswer)
    assert result == AIResult(True, text='{"answer":"ok"}', input_tokens=3, output_tokens=6)
    assert seen["headers"]["x-goog-api-key"] == "synthetic-key"
    assert seen["json"]["generationConfig"]["responseMimeType"] == "application/json"
    assert (
        seen["json"]["generationConfig"]["responseJsonSchema"] == ApprovedAnswer.model_json_schema()
    )
    assert "synthetic-key" not in repr(result)


def test_gemini_fails_closed_without_key_and_hides_http_errors(monkeypatch):
    monkeypatch.setattr(gemini.secrets, "credential_storage_available", lambda: True)
    monkeypatch.setattr(gemini.secrets.keyring, "get_password", lambda *_: None)
    assert gemini.GeminiProvider().complete("private", response_schema=ApprovedAnswer) == AIResult(
        False, reason="Gemini API key unavailable"
    )
    monkeypatch.setattr(gemini.secrets.keyring, "get_password", lambda *_: "synthetic-key")
    monkeypatch.setattr(
        gemini.httpx,
        "post",
        lambda *a, **kw: httpx.Response(500, request=httpx.Request("POST", "https://example.test")),
    )
    result = gemini.GeminiProvider().complete("private", response_schema=ApprovedAnswer)
    assert result == AIResult(False, reason="Gemini request failed")
    assert "private" not in repr(result) and "synthetic-key" not in repr(result)


def test_gemini_marks_only_explicit_503_as_retryable(monkeypatch):
    monkeypatch.setattr(gemini.secrets, "credential_storage_available", lambda: True)
    monkeypatch.setattr(gemini.secrets.keyring, "get_password", lambda *_: "synthetic-key")
    monkeypatch.setattr(
        gemini.httpx,
        "post",
        lambda *a, **kw: httpx.Response(503, request=httpx.Request("POST", "https://example.test")),
    )
    assert gemini.GeminiProvider().complete(
        "synthetic", response_schema=ApprovedAnswer
    ) == AIResult(False, reason="Gemini request failed", retryable=True)
    monkeypatch.setattr(
        gemini.httpx,
        "post",
        lambda *a, **kw: httpx.Response(429, request=httpx.Request("POST", "https://example.test")),
    )
    assert (
        not gemini.GeminiProvider().complete("synthetic", response_schema=ApprovedAnswer).retryable
    )
