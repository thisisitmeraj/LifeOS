"""AI provider boundary. Deterministic application paths remain authoritative."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class AIResult:
    available: bool
    text: str | None = None
    reason: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    retryable: bool = False


class AIProvider(Protocol):
    def complete(self, prompt: str, **kwargs: object) -> AIResult: ...


class RulesOnlyProvider:
    def complete(self, prompt: str, **kwargs: object) -> AIResult:
        return AIResult(available=False, reason="AI unavailable")
