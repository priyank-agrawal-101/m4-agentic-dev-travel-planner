import json
from io import BytesIO
from urllib.error import HTTPError

import pytest
from pydantic import SecretStr

from dubai_planner.adapters.compatible_llm import CompatibleModelClient
from dubai_planner.agents.state import ParsedRequirements
from dubai_planner.domain.errors import ConfigurationError, ModelOutputError, ProviderDegradedError


def test_groq_model_payload_and_structured_response(monkeypatch: pytest.MonkeyPatch) -> None:
    requests = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, count: int) -> bytes:
            return json.dumps(
                {
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {
                                "content": json.dumps(
                                    {
                                        "destination": "Dubai",
                                        "duration_days": 4,
                                        "total_budget_aed": "5000",
                                    }
                                )
                            },
                        }
                    ]
                }
            ).encode()

    def open_request(request, timeout):
        requests.append((request, timeout))
        return Response()

    monkeypatch.setattr("dubai_planner.adapters.compatible_llm.urlopen", open_request)
    client = CompatibleModelClient("groq", "openai/gpt-oss-120b", SecretStr("fixture-secret"))
    parsed = client.generate("JSON requirements", ParsedRequirements)
    assert parsed.duration_days == 4
    request, timeout = requests[0]
    payload = json.loads(request.data)
    assert request.full_url == "https://api.groq.com/openai/v1/chat/completions"
    assert payload["model"] == "openai/gpt-oss-120b" and payload["response_format"] == {
        "type": "json_object"
    }
    assert payload["reasoning_effort"] == "low" and timeout == 10


def test_openrouter_reasoner_uses_standard_token_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    requests = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, count):
            return (
                b'{"choices":[{"finish_reason":"stop","message":'
                b'{"content":"{\\"destination\\":\\"Dubai\\"}"}}]}'
            )

    def open_request(request, timeout):
        requests.append(request)
        return Response()

    monkeypatch.setattr("dubai_planner.adapters.compatible_llm.urlopen", open_request)
    CompatibleModelClient(
        "openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free", SecretStr("fixture-key")
    ).generate("JSON", ParsedRequirements)
    payload = json.loads(requests[0].data)
    assert payload["max_tokens"] == 4096 and "max_completion_tokens" not in payload
    assert "response_format" not in payload
    assert payload["reasoning"]["exclude"] is True


def test_adapter_errors_do_not_expose_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    def denied(request, timeout):
        raise HTTPError(request.full_url, 401, "fixture-secret", {}, None)

    monkeypatch.setattr("dubai_planner.adapters.compatible_llm.urlopen", denied)
    with pytest.raises(ConfigurationError) as error:
        CompatibleModelClient("groq", "openai/gpt-oss-120b", SecretStr("fixture-secret")).generate(
            "JSON", ParsedRequirements
        )
    assert "fixture-secret" not in str(error.value)


def test_openrouter_degraded_endpoint_is_not_a_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def degraded(request, timeout):
        raise HTTPError(
            request.full_url,
            400,
            "Bad Request",
            {},
            BytesIO(b'{"error":{"message":"DEGRADED function cannot be invoked"}}'),
        )

    monkeypatch.setattr("dubai_planner.adapters.compatible_llm.urlopen", degraded)
    with pytest.raises(ProviderDegradedError, match="temporarily degraded"):
        CompatibleModelClient(
            "openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free", SecretStr("fixture-key")
        ).generate("JSON", ParsedRequirements)


def test_adapter_rejects_incomplete_structured_output(monkeypatch: pytest.MonkeyPatch) -> None:
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, count):
            return b'{"choices":[{"finish_reason":"length","message":{"content":"{}"}}]}'

    monkeypatch.setattr(
        "dubai_planner.adapters.compatible_llm.urlopen", lambda request, timeout: Response()
    )
    with pytest.raises(ModelOutputError):
        CompatibleModelClient("groq", "openai/gpt-oss-120b", SecretStr("fixture-key")).generate(
            "JSON", ParsedRequirements
        )


def test_ollama_cloud_reviewer_uses_native_api_and_validates_notes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dubai_planner.adapters.ollama_llm import OllamaModelClient
    from dubai_planner.agents.state import QualitativeReview

    requests = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, count):
            return json.dumps(
                {
                    "done": True,
                    "done_reason": "stop",
                    "message": {
                        "content": json.dumps(
                            {"notes": ["Check hotel availability"], "suggestions": []}
                        ),
                        "thinking": "not exported",
                    },
                }
            ).encode()

    def open_request(request, timeout):
        requests.append(request)
        return Response()

    monkeypatch.setattr("dubai_planner.adapters.ollama_llm.urlopen", open_request)
    notes = OllamaModelClient("nemotron-3-ultra:cloud", SecretStr("fixture-key")).generate(
        "Review JSON", QualitativeReview
    )
    assert notes.notes == ("Check hotel availability",)
    payload = json.loads(requests[0].data)
    assert requests[0].full_url == "https://ollama.com/api/chat"
    assert payload["model"] == "nemotron-3-ultra" and payload["stream"] is False
    assert "format" not in payload
