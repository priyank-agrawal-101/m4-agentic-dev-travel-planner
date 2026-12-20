from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.result import PlanningResult
from dubai_planner.services.pdf_export import export_pdf
from dubai_planner.services.planning import PlanningService


def test_pdf_preserves_stored_itinerary_costs_status_and_evidence() -> None:
    snapshot = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    result = PlanningService(snapshot).plan(
        TravelRequirements(
            duration_days=4,
            total_budget_aed="5000",
            interests=("culture", "local_food", "beaches"),
        )
    )
    before = result.model_dump_json()
    data = export_pdf(result)
    assert data.startswith(b"%PDF-") and len(data) < 2097152
    reader = PdfReader(BytesIO(data))
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert "Status: completed" in text and str(result.run_id) in text
    assert all(f"Day {day.day}:" in text for day in result.days)
    assert result.budget and f"{result.budget.planning_total_aed:,.2f}" in text
    assert "Review and uncertainties" in text and "Assumptions" in text and "Sources" in text
    assert all(source.source_id in text for source in result.sources)
    assert result.model_dump_json() == before
    assert data == export_pdf(result)


def test_pdf_keeps_unresolved_draft_and_budget_violation_visible() -> None:
    snapshot = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    result = PlanningService(snapshot).plan(
        TravelRequirements(duration_days=1, total_budget_aed="1")
    )
    text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(export_pdf(result))).pages)
    assert "Status: constraints unresolved" in text
    assert "BUDGET_EXCEEDED" in text and "BLOCKING" in text
    assert "Day 1:" in text


def test_pdf_wraps_and_escapes_long_stop_names(completed_result: PlanningResult) -> None:
    day = completed_result.days[0]
    name = "Cafe <test> & café " + "long venue name " * 150
    changed = completed_result.model_copy(
        update={
            "days": (
                day.model_copy(update={"stops": (day.stops[0].model_copy(update={"name": name}),)}),
            )
        }
    )
    pages = PdfReader(BytesIO(export_pdf(changed))).pages
    text = "\n".join(page.extract_text() for page in pages)
    assert "Cafe <test> & café" in text
    assert len(pages) > 1
