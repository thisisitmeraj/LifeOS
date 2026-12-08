"""Gemini Developer API adapter with credentials read through the secrets boundary."""

import httpx
from pydantic import BaseModel

from app import secrets
from app.ai import AIResult

KEY_NAME = "gemini-api-key"
MODEL = "gemini-2.5-flash"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


class GeminiProvider:
    def __init__(self, timeout: float = 20):
        self.timeout = timeout

    def complete(
        self,
        prompt: str,
        *,
        response_schema: type[BaseModel],
        max_output_tokens: int = 1024,
    ) -> AIResult:
        if not secrets.credential_storage_available():
            return AIResult(False, reason="Credential storage unavailable")
        try:
            key = secrets.get_secret(KEY_NAME)
        except Exception:
            return AIResult(False, reason="Credential storage unavailable")
        if not isinstance(key, str) or not key.strip():
            return AIResult(False, reason="Gemini API key unavailable")
        try:
            response = httpx.post(
                URL,
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "responseJsonSchema": response_schema.model_json_schema(),
                        # Gemini's maxOutputTokens includes thinking tokens.
                        "maxOutputTokens": max_output_tokens,
                    },
                },
                timeout=self.timeout,
                follow_redirects=False,
            )
            response.raise_for_status()
            body = response.json()
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            usage = body.get("usageMetadata", {})
            input_tokens = usage.get("promptTokenCount")
            output_tokens = usage.get("candidatesTokenCount")
            if output_tokens is not None:
                output_tokens += usage.get("thoughtsTokenCount", 0)
            return AIResult(
                True,
                text=text,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
        except httpx.HTTPStatusError as exc:
            return AIResult(
                False,
                reason="Gemini request failed",
                retryable=exc.response.status_code == 503,
            )
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
            return AIResult(False, reason="Gemini request failed")
