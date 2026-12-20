import json
from pathlib import Path

import pytest

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.config import Settings
from dubai_planner.entrypoints import planning_cli
from dubai_planner.services.planning import PlanningService


@pytest.fixture
def configured(monkeypatch: pytest.MonkeyPatch) -> None:
    snapshot = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    monkeypatch.setattr(
        planning_cli, "build_planning_service", lambda settings: PlanningService(snapshot)
    )
    monkeypatch.setattr(planning_cli, "load_settings", lambda: Settings())


def test_cli_writes_checked_json_without_a_model(configured: None, tmp_path: Path) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"duration_days": 1, "total_budget_aed": "1000"}))
    output = tmp_path / "result.json"
    assert planning_cli.run_plan(request, None, "json", output) == 0
    result = json.loads(output.read_text())
    assert result["status"] == "completed" and result["review"]["passed"]


def test_cli_keeps_unresolved_markdown_and_nonzero_exit(configured: None, tmp_path: Path) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"duration_days": 4, "total_budget_aed": "1"}))
    output = tmp_path / "result.md"
    assert planning_cli.run_plan(request, None, "markdown", output) == 2
    assert (
        "constraints_unresolved" in output.read_text() and "BUDGET_EXCEEDED" in output.read_text()
    )


def test_cli_invalid_inputs_report_field_errors(
    configured: None, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"duration_days": 8, "total_budget_aed": "0"}))
    assert planning_cli.run_plan(request, None, "json", None) == 1
    error = json.loads(capsys.readouterr().err)
    assert error["code"] == "invalid_input"
    assert all("input" not in item for item in error["errors"])
