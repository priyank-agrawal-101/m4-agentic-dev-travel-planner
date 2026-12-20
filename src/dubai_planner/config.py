"""Typed settings; loading is performed only at the composition root."""

from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from dubai_planner.domain.common import NonEmpty


class ExecutionMode(StrEnum):
    FIXTURE = "fixture"
    LIVE = "live"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=None, env_ignore_empty=True, extra="ignore", frozen=True
    )

    execution_mode: ExecutionMode = ExecutionMode.FIXTURE
    llm_provider: NonEmpty | None = None
    llm_model: NonEmpty | None = None
    llm_api_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    review_llm_provider: NonEmpty | None = None
    review_llm_model: NonEmpty | None = None
    review_llm_api_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    reasoning_llm_provider: NonEmpty | None = None
    reasoning_llm_model: NonEmpty | None = None
    reasoning_llm_api_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    reasoning_timeout_seconds: Annotated[float, Field(gt=0, le=120)] = 30
    review_timeout_seconds: Annotated[float, Field(gt=0, le=120)] = 30
    run_timeout_seconds: Annotated[float, Field(gt=0, le=600)] = 90
    dataset_path: Path = Path("data/curated")
    enable_external_place_enrichment: bool = False
    enable_weather: bool = False
    overpass_endpoint: AnyHttpUrl | None = None
    max_revisions: Annotated[int, Field(ge=0, le=2)] = 2
    max_model_calls_per_run: Annotated[int, Field(ge=1, le=100)] = 12
    contingency_rate: Annotated[Decimal, Field(ge=0, le=1, allow_inf_nan=False)] = Decimal("0.10")
    transition_buffer_minutes: Annotated[int, Field(ge=0, le=120)] = 15
    http_timeout_seconds: Annotated[float, Field(gt=0, le=120, allow_inf_nan=False)] = 10
    max_network_retries: Annotated[int, Field(ge=0, le=5)] = 2
    backend_database_path: Path = Path("data/runtime/planner.sqlite3")
    backend_service_token: SecretStr | None = Field(default=None, exclude=True, repr=False)
    session_signing_secret: SecretStr | None = Field(default=None, exclude=True, repr=False)
    job_concurrency: Literal[1] = 1
    job_lease_seconds: Annotated[float, Field(ge=5, le=120)] = 20
    worker_poll_seconds: Annotated[float, Field(gt=0, le=10)] = 0.25
    anonymous_retention_hours: Annotated[int, Field(ge=1, le=168)] = 24
    max_active_runs_per_session: Annotated[int, Field(ge=1, le=10)] = 2
    max_daily_runs_per_session: Annotated[int, Field(ge=1, le=100)] = 20
    allowed_frontend_origins: tuple[str, ...] = ("http://localhost:3000",)
    max_request_bytes: Annotated[int, Field(ge=8192, le=131072)] = 65536
    max_response_bytes: Annotated[int, Field(ge=262144, le=4194304)] = 2097152

    @field_validator("job_concurrency", mode="before")
    @classmethod
    def parse_job_concurrency(cls, value: object) -> object:
        return 1 if value == "1" else value

    @model_validator(mode="after")
    def configured_features(self) -> "Settings":
        if self.execution_mode == ExecutionMode.LIVE:
            if (
                not self.llm_provider
                or not self.llm_model
                or self.llm_api_key is None
                or not self.llm_api_key.get_secret_value().strip()
            ):
                raise ValueError("Live mode requires LLM_PROVIDER, LLM_MODEL, and LLM_API_KEY")
        if self.enable_external_place_enrichment and self.overpass_endpoint is None:
            raise ValueError("Place enrichment requires a policy-reviewed OVERPASS_ENDPOINT")
        return self
