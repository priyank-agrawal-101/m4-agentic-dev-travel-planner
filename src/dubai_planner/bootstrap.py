"""Composition root for Phase 0's explicitly scripted foundation check."""

from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from dubai_planner.adapters.compatible_llm import CompatibleModelClient
from dubai_planner.adapters.fakes import (
    FakePlaceCatalog,
    FakeRouteEstimator,
    FakeStructuredModelClient,
)
from dubai_planner.adapters.json_catalog import CatalogSnapshot, JsonCatalog
from dubai_planner.adapters.ollama_llm import OllamaModelClient
from dubai_planner.agents.workflow import AgentWorkflow
from dubai_planner.config import ExecutionMode, Settings
from dubai_planner.domain.errors import ConfigurationError
from dubai_planner.domain.ports import PlaceCatalog, RouteEstimator, StructuredModelClient
from dubai_planner.services.planning import PlanningService


def load_settings(project_root: Path | None = None) -> Settings:
    """Read this project's environment once; do not print raw validation inputs."""
    root = (project_root or Path.cwd()).resolve()
    env_file = root / ".env"
    try:
        settings = Settings(_env_file=env_file if env_file.exists() else None)
    except ValidationError as error:
        raise ConfigurationError(
            "Invalid settings; check the documented configuration fields"
        ) from error
    return settings.model_copy(
        update={
            "dataset_path": (root / settings.dataset_path).resolve(),
            "backend_database_path": (root / settings.backend_database_path).resolve(),
        }
    )


def load_catalog(settings: Settings) -> CatalogSnapshot:
    """Pin one validated snapshot for a run and reuse it through every revision."""
    return JsonCatalog.load(settings.dataset_path)


def build_planning_service(
    settings: Settings, snapshot: CatalogSnapshot | None = None
) -> PlanningService:
    return PlanningService(
        snapshot or load_catalog(settings),
        contingency_rate=settings.contingency_rate,
        transition_buffer_minutes=settings.transition_buffer_minutes,
    )


def build_agent_workflow(
    settings: Settings,
    model: StructuredModelClient | None = None,
    reviewer: StructuredModelClient | None = None,
    snapshot: CatalogSnapshot | None = None,
) -> AgentWorkflow:
    if model is None:
        if not settings.llm_provider or not settings.llm_model or not settings.llm_api_key:
            raise ConfigurationError(
                "Agent workflow requires a configured main LLM or an injected fixture"
            )
        model = CompatibleModelClient(
            settings.llm_provider,
            settings.llm_model,
            settings.llm_api_key,
            settings.http_timeout_seconds,
        )
    review_fields = (
        settings.review_llm_provider,
        settings.review_llm_model,
        settings.review_llm_api_key,
    )
    if reviewer is None and any(review_fields):
        if not all(review_fields):
            raise ConfigurationError(
                "Configure all three REVIEW_LLM fields for the separate reviewer"
            )
        assert (
            settings.review_llm_provider
            and settings.review_llm_model
            and settings.review_llm_api_key
        )
        if settings.review_llm_provider == "ollama":
            reviewer = OllamaModelClient(
                settings.review_llm_model,
                settings.review_llm_api_key,
                settings.review_timeout_seconds,
            )
        else:
            reviewer = CompatibleModelClient(
                settings.review_llm_provider,
                settings.review_llm_model,
                settings.review_llm_api_key,
                settings.review_timeout_seconds,
            )
    reasoner: StructuredModelClient | None = None
    reasoning_fields = (
        settings.reasoning_llm_provider,
        settings.reasoning_llm_model,
        settings.reasoning_llm_api_key,
    )
    if any(reasoning_fields):
        if not all(reasoning_fields):
            raise ConfigurationError(
                "Configure all three REASONING_LLM fields for a dedicated reasoning model"
            )
        assert (
            settings.reasoning_llm_provider
            and settings.reasoning_llm_model
            and settings.reasoning_llm_api_key
        )
        if settings.reasoning_llm_provider == "ollama":
            reasoner = OllamaModelClient(
                settings.reasoning_llm_model,
                settings.reasoning_llm_api_key,
                settings.reasoning_timeout_seconds,
            )
        else:
            reasoner = CompatibleModelClient(
                settings.reasoning_llm_provider,
                settings.reasoning_llm_model,
                settings.reasoning_llm_api_key,
                settings.reasoning_timeout_seconds,
            )
    return AgentWorkflow(
        build_planning_service(settings, snapshot),
        model,
        reviewer=reviewer,
        reasoner=reasoner,
        reasoning_timeout_seconds=settings.reasoning_timeout_seconds,
        review_timeout_seconds=settings.review_timeout_seconds,
        max_revisions=settings.max_revisions,
        call_cap=settings.max_model_calls_per_run,
        model_timeout_seconds=settings.http_timeout_seconds,
        run_timeout_seconds=settings.run_timeout_seconds,
        network_retries=settings.max_network_retries,
    )


@dataclass(frozen=True)
class FoundationContext:
    settings: Settings
    model: StructuredModelClient
    catalog: PlaceCatalog
    routes: RouteEstimator


def build_fixture_context(
    settings: Settings, model: StructuredModelClient | None = None
) -> FoundationContext:
    """Inject fixture providers without creating a dataset, graph, or network client."""
    if settings.execution_mode != ExecutionMode.FIXTURE:
        raise ConfigurationError("The Phase 0 check requires EXECUTION_MODE=fixture")
    fixture = {
        "duration_days": 4,
        "total_budget_aed": "5000.00",
        "travelers": 1,
        "interests": ["culture", "local_food", "beaches"],
        "soft_preferences": ["Affordable accommodation", "Prefer quieter places"],
        "assumptions": [{"code": "UNDATED_TRIP", "message": "Days are not calendar-dated"}],
    }
    return FoundationContext(
        settings=settings,
        model=model if model is not None else FakeStructuredModelClient((fixture,)),
        catalog=FakePlaceCatalog(),
        routes=FakeRouteEstimator(),
    )
