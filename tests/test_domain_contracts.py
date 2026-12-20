from datetime import datetime, time
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from dubai_planner.domain.catalog import Coordinates
from dubai_planner.domain.common import (
    DUBAI_TIMEZONE,
    DurationRange,
    LocalTimeWindow,
    MoneyRange,
    PlanningStatus,
)
from dubai_planner.domain.evidence import (
    EvidenceKind,
    EvidenceMetadata,
    EvidenceOrigin,
    EvidenceValue,
)
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import IssueCode, ReviewReport, Severity, ValidationIssue


def test_decimal_money_round_trips_as_exact_strings(completed_result: PlanningResult) -> None:
    payload = completed_result.model_dump(mode="json")
    assert payload["requirements"]["total_budget_aed"] == "500.00"
    assert payload["budget"]["remaining_aed"] == "390.00"
    assert (
        PlanningResult.model_validate_json(completed_result.model_dump_json()) == completed_result
    )
    price = MoneyRange(low=Decimal("0.10"), high=Decimal("0.20"))
    assert price.model_dump(mode="json") == {"low": "0.10", "high": "0.20", "currency": "AED"}


@pytest.mark.parametrize("budget", ["0", "-1", "NaN", "Infinity", "5.001"])
def test_invalid_budget_is_rejected(budget: str) -> None:
    with pytest.raises(ValidationError):
        TravelRequirements.model_validate({"duration_days": 4, "total_budget_aed": budget})


@pytest.mark.parametrize("days", [0, 8, True, "4", 4.0])
def test_duration_requires_a_supported_integer(days: object) -> None:
    with pytest.raises(ValidationError):
        TravelRequirements.model_validate({"duration_days": days, "total_budget_aed": "5000"})


def test_unknown_fields_and_missing_essentials_are_rejected() -> None:
    with pytest.raises(ValidationError):
        TravelRequirements.model_validate({"total_budget_aed": "5000"})
    with pytest.raises(ValidationError):
        TravelRequirements.model_validate(
            {"duration_days": 4, "total_budget_aed": "5000", "booking_token": "untrusted"}
        )


def test_date_range_must_match_inclusive_trip_duration() -> None:
    with pytest.raises(ValidationError, match="Inclusive date range"):
        TravelRequirements.model_validate(
            {
                "duration_days": 4,
                "total_budget_aed": "5000",
                "start_date": "2026-12-20",
                "end_date": "2026-12-22",
            }
        )


def test_unknown_money_is_distinct_from_free_and_ranges_are_ordered() -> None:
    with pytest.raises(ValidationError):
        MoneyRange.model_validate({"low": None, "high": "10"})
    with pytest.raises(ValidationError):
        MoneyRange(low=Decimal("10"), high=Decimal("5"))
    with pytest.raises(ValidationError):
        DurationRange(low=20, high=10)
    assert MoneyRange(low=Decimal("0"), high=Decimal("0")).high == 0


def test_time_contract_is_dubai_local_and_same_day() -> None:
    assert datetime(2026, 12, 19, 12, tzinfo=DUBAI_TIMEZONE).utcoffset().total_seconds() == 14400
    with pytest.raises(ValidationError):
        LocalTimeWindow(start=time(20), end=time(9))
    with pytest.raises(ValidationError):
        LocalTimeWindow.model_validate({"start": "09:00:00+04:00", "end": "10:00:00+04:00"})


def test_completed_status_requires_complete_reviewed_payload() -> None:
    with pytest.raises(ValidationError, match="Completed results"):
        PlanningResult(run_id=uuid4(), status=PlanningStatus.COMPLETED)


def test_completed_status_rejects_changed_budget_and_wrong_day_count(
    completed_result: PlanningResult,
) -> None:
    payload = completed_result.model_dump(mode="json")
    payload["budget"]["requested_budget_aed"] = "600.00"
    with pytest.raises(ValidationError, match="unchanged requested budget"):
        PlanningResult.model_validate(payload)
    payload = completed_result.model_dump(mode="json")
    payload["days"] = []
    with pytest.raises(ValidationError, match="consecutive"):
        PlanningResult.model_validate(payload)


def test_review_cannot_claim_pass_with_blocking_issues() -> None:
    issue = ValidationIssue(
        code=IssueCode.BUDGET_EXCEEDED,
        severity=Severity.BLOCKING,
        message="Over budget",
    )
    with pytest.raises(ValidationError):
        ReviewReport(passed=True, issues=(issue,))
    assert ReviewReport(passed=False, issues=(issue,)).passed is False


@pytest.mark.parametrize("status", ["clarification_required", "constraints_unresolved", "failed"])
def test_non_success_statuses_require_actionable_context(status: str) -> None:
    with pytest.raises(ValidationError):
        PlanningResult.model_validate({"run_id": str(uuid4()), "status": status})


def test_evidence_requires_sources_or_disclosed_method() -> None:
    with pytest.raises(ValidationError):
        EvidenceMetadata(kind=EvidenceKind.PRIMARY_SOURCE, origin=EvidenceOrigin.OFFICIAL_PAGE)
    with pytest.raises(ValidationError):
        EvidenceMetadata(kind=EvidenceKind.CURATED_ESTIMATE, origin=EvidenceOrigin.MANUAL_ESTIMATE)
    with pytest.raises(ValidationError):
        EvidenceMetadata(kind=EvidenceKind.ASSUMED, origin=EvidenceOrigin.MANUAL_ESTIMATE)


def test_generic_evidence_and_coordinate_validation(estimate_evidence: EvidenceMetadata) -> None:
    value = EvidenceValue[int](value=15, evidence=estimate_evidence)
    assert value.value == 15
    with pytest.raises(ValidationError):
        Coordinates(latitude=91, longitude=55)


def test_domain_models_cannot_be_mutated(completed_result: PlanningResult) -> None:
    with pytest.raises(ValidationError, match="frozen"):
        completed_result.status = PlanningStatus.FAILED
