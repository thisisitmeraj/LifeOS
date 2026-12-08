from app.ai import AIProvider, AIResult, RulesOnlyProvider


def test_rules_only_provider_reports_unavailable_without_echoing_input():
    prompt = "synthetic private fixture"
    provider: AIProvider = RulesOnlyProvider()
    result = provider.complete(prompt)
    assert result == AIResult(available=False, reason="AI unavailable")
    assert prompt not in repr(result)
