from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from dubai_planner.adapters.fakes import (
    FakePlaceCatalog,
    FakeRouteEstimator,
    FakeStructuredModelClient,
)
from dubai_planner.bootstrap import build_fixture_context, load_settings
from dubai_planner.config import ExecutionMode, Settings
from dubai_planner.domain.catalog import Place, RouteEstimate
from dubai_planner.domain.common import Interest, TransportMode
from dubai_planner.domain.errors import (
    ConfigurationError,
    DatasetValidationError,
    ModelOutputError,
    ProviderUnavailableError,
    RecordNotFoundError,
)
from dubai_planner.domain.ports import PlaceCatalog, RouteEstimator, StructuredModelClient
from dubai_planner.domain.requirements import TravelRequirements


def test_fixture_defaults_and_secret_fields_are_not_serialized() -> None:
    settings = Settings(
        execution_mode=ExecutionMode.FIXTURE,
        llm_api_key=SecretStr("fixture-secret"),
        backend_service_token=SecretStr("backend-secret"),
        session_signing_secret=SecretStr("session-secret"),
    )
    assert not settings.enable_weather and not settings.enable_external_place_enrichment
    assert settings.max_revisions == 2 and settings.max_model_calls_per_run == 12
    assert "secret" not in settings.model_dump_json()
    assert "fixture-secret" not in repr(settings)


def test_live_mode_requires_complete_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValidationError, match="Live mode requires"):
        Settings(execution_mode=ExecutionMode.LIVE)
    with pytest.raises(ConfigurationError, match="fixture"):
        build_fixture_context(
            Settings(
                execution_mode=ExecutionMode.LIVE,
                llm_provider="configured-provider",
                llm_model="configured-model",
                llm_api_key=SecretStr("fixture-key"),
            )
        )


def test_enrichment_requires_deliberate_endpoint_selection() -> None:
    with pytest.raises(ValidationError, match="policy-reviewed"):
        Settings(enable_external_place_enrichment=True, overpass_endpoint=None)


def test_environment_loading_and_path_resolution_are_at_composition_root(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("EXECUTION_MODE=fixture\nDATASET_PATH=custom-catalog\n")
    settings = load_settings(tmp_path)
    assert settings.dataset_path == tmp_path / "custom-catalog"
    assert settings.backend_database_path == tmp_path / "data/runtime/planner.sqlite3"
    assert not settings.dataset_path.exists()


def test_invalid_environment_error_does_not_echo_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("EXECUTION_MODE", raising=False)
    (tmp_path / ".env").write_text("EXECUTION_MODE=invalid\nLLM_API_KEY=private-fixture-key\n")
    with pytest.raises(ConfigurationError) as caught:
        load_settings(tmp_path)
    assert "private-fixture-key" not in str(caught.value)


def test_model_fake_is_injectable_and_validates_structured_responses() -> None:
    client: StructuredModelClient = FakeStructuredModelClient(
        ({"duration_days": 2, "total_budget_aed": "500.10"},)
    )
    context = build_fixture_context(Settings(execution_mode=ExecutionMode.FIXTURE), model=client)
    result = context.model.generate("A scripted schema check", TravelRequirements)
    assert result.duration_days == 2 and result.total_budget_aed == Decimal("500.10")


def test_model_fake_reports_schema_failure_and_exhaustion() -> None:
    client = FakeStructuredModelClient(({"duration_days": 9},))
    with pytest.raises(ModelOutputError):
        client.generate("Invalid scripted output", TravelRequirements)
    with pytest.raises(ProviderUnavailableError):
        client.generate("No scripted output left", TravelRequirements)
    assert client.call_count == 2


def test_catalog_fake_filters_and_does_not_invent_missing_records(sample_place: Place) -> None:
    catalog: PlaceCatalog = FakePlaceCatalog((sample_place,))
    assert catalog.search_places((Interest.CULTURE,)) == (sample_place,)
    assert catalog.search_places((Interest.BEACHES,)) == ()
    with pytest.raises(RecordNotFoundError):
        catalog.get_place("missing")
    with pytest.raises(DatasetValidationError):
        FakePlaceCatalog((sample_place, sample_place))


def test_route_fake_preserves_direction_and_mode(sample_route: RouteEstimate) -> None:
    routes: RouteEstimator = FakeRouteEstimator((sample_route,))
    assert routes.estimate("culture-1", "culture-2", TransportMode.WALKING) == sample_route
    with pytest.raises(RecordNotFoundError):
        routes.estimate("culture-2", "culture-1", TransportMode.WALKING)
    with pytest.raises(RecordNotFoundError):
        routes.estimate("culture-1", "culture-2", TransportMode.TAXI)
