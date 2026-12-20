from pathlib import Path

import pytest

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.agents.checkpoints import ProjectCheckpointSerializer
from dubai_planner.domain.common import ClarificationQuestion, Interest, Pace, TransportMode
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.review import IssueCode
from dubai_planner.services.planning import PlanningService


def test_checkpoint_round_trip_preserves_urls_models_and_tuples() -> None:
    service = PlanningService(
        JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    )
    result = service.plan(
        TravelRequirements.model_validate({"duration_days": 4, "total_budget_aed": "5000"})
    )
    value = {
        "result": result,
        "questions": (
            ClarificationQuestion(
                question_id="duration_days", field="duration_days", question="How many days?"
            ),
        ),
    }
    serde = ProjectCheckpointSerializer()
    assert serde.loads_typed(serde.dumps_typed(value)) == value


def test_checkpoint_rejects_unknown_model_tags() -> None:
    serde = ProjectCheckpointSerializer()
    malformed = serde.dumps_typed({"__planner_model__": "unknown.module.Class", "payload": {}})
    with pytest.raises(ValueError, match="Unregistered"):
        serde.loads_typed(malformed)


def test_checkpoint_preserves_raw_preference_enums_and_revision_directives() -> None:
    value = {
        "corrections": {
            "interests": (Interest.CULTURE, Interest.BEACHES),
            "transport_preferences": (TransportMode.WALKING,),
            "pace": Pace.RELAXED,
        },
        "directives": (IssueCode.BUDGET_EXCEEDED,),
    }
    serde = ProjectCheckpointSerializer()
    restored = serde.loads_typed(serde.dumps_typed(value))
    assert restored == value
    assert restored["corrections"]["interests"][0] is Interest.CULTURE
    assert restored["directives"][0] is IssueCode.BUDGET_EXCEEDED


def test_dotenv_single_worker_literal_parses_without_exposing_secrets(tmp_path: Path) -> None:
    from dubai_planner.bootstrap import load_settings

    (tmp_path / ".env").write_text("JOB_CONCURRENCY=1\nLLM_API_KEY=fixture-secret\n")
    settings = load_settings(tmp_path)
    assert settings.job_concurrency == 1
    assert "fixture-secret" not in repr(settings)
