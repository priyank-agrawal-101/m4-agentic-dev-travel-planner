"""Ollama Cloud chat adapter with bounded local JSON/schema validation."""

import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import SecretStr, ValidationError

from dubai_planner.domain.errors import (
    ConfigurationError,
    ModelOutputError,
    ProviderUnavailableError,
)
from dubai_planner.domain.ports import ResponseT


@dataclass(frozen=True)
class OllamaModelClient:
    model: str
    api_key: SecretStr
    timeout_seconds: float = 10
    max_output_tokens: int = 2048

    def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
        # Direct cloud API uses the server model name; :cloud is the local-client alias.
        model = self.model.removesuffix(":cloud")
        system = (
            "Return only a JSON object matching this schema, without markdown fences. "
            "Keep each note/suggestion under 250 characters; no private reasoning.\n"
            + json.dumps(response_model.model_json_schema())
        )
        payload = {
            "model": model,
            "stream": False,
            "think": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "options": {"temperature": 0, "num_predict": self.max_output_tokens},
        }
        # Ollama Cloud currently has no schema-constrained structured-output feature.
        request = Request(
            "https://ollama.com/api/chat",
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
                raise ModelOutputError("Ollama response exceeds the supported size")
            parsed = json.loads(raw)
            if parsed.get("error"):
                raise ConfigurationError("Ollama Cloud rejected the configured request")
            if parsed.get("done") is not True or parsed.get("done_reason") not in (None, "stop"):
                raise ModelOutputError("Ollama did not finish a complete response")
            return response_model.model_validate_json(parsed["message"]["content"])
        except HTTPError as error:
            if error.code in (400, 401, 402, 403, 404):
                raise ConfigurationError(
                    f"Ollama configuration rejected (HTTP {error.code})"
                ) from None
            raise ProviderUnavailableError(f"Ollama unavailable (HTTP {error.code})") from None
        except (URLError, TimeoutError, OSError):
            raise ProviderUnavailableError("Ollama request failed or timed out") from None
        except (ValueError, KeyError, TypeError, ValidationError):
            raise ModelOutputError("Ollama response failed the JSON/schema contract") from None
