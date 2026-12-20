"""Bounded OpenAI-compatible HTTP adapter with validated JSON responses."""

import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import SecretStr, ValidationError

from dubai_planner.domain.errors import (
    ConfigurationError,
    ModelOutputError,
    ProviderDegradedError,
    ProviderUnavailableError,
)
from dubai_planner.domain.ports import ResponseT

ENDPOINTS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}


@dataclass(frozen=True)
class CompatibleModelClient:
    provider: str
    model: str
    api_key: SecretStr
    timeout_seconds: float = 10
    max_output_tokens: int = 4096

    def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
        if self.provider not in ENDPOINTS:
            raise ConfigurationError("Unsupported LLM provider; use groq, openai or openrouter")
        system = (
            "Return only a JSON object matching this schema. Do not invent missing facts.\n"
            + json.dumps(response_model.model_json_schema())
        )
        payload: dict[str, object] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
            "max_completion_tokens": self.max_output_tokens,
        }
        if "gpt-oss" in self.model and self.provider == "groq":
            payload["reasoning_effort"] = "low"
        if self.provider == "openrouter":
            payload["max_tokens"] = payload.pop("max_completion_tokens")
            if self.model == "nvidia/nemotron-3-ultra-550b-a55b:free":
                # The published model capabilities exclude response_format.
                payload.pop("response_format")
                payload["reasoning"] = {"effort": "low", "exclude": True}
        request = Request(
            ENDPOINTS[self.provider],
            data=json.dumps(payload).encode(),
            method="POST",
            headers={
                "Authorization": "Bearer " + self.api_key.get_secret_value(),
                "Content-Type": "application/json",
                "User-Agent": "dubai-planner/0.1",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ModelOutputError("Provider response exceeds the supported size")
            payload_response = json.loads(raw)
            choice = payload_response["choices"][0]
            if choice.get("finish_reason") not in (None, "stop"):
                raise ModelOutputError("Provider did not finish a complete structured response")
            content = choice["message"]["content"]
            if not isinstance(content, str):
                raise ModelOutputError("Provider returned no structured text")
            return response_model.model_validate_json(content)
        except HTTPError as error:
            if self.provider == "openrouter" and error.code == 400:
                detail = error.read(8192).decode(errors="replace")
                if "DEGRADED" in detail:
                    raise ProviderDegradedError(
                        "OpenRouter model endpoint is temporarily degraded"
                    ) from None
            if error.code in (400, 401, 403, 404):
                raise ConfigurationError(
                    f"LLM configuration rejected (HTTP {error.code})"
                ) from None
            raise ProviderUnavailableError(
                f"LLM provider unavailable (HTTP {error.code})"
            ) from None
        except (URLError, TimeoutError, OSError):
            raise ProviderUnavailableError("LLM request failed or timed out") from None
        except (ValueError, KeyError, IndexError, TypeError, ValidationError):
            raise ModelOutputError("LLM response failed the structured output contract") from None
