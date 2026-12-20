"""Review outcomes and bounded revision records."""

from enum import StrEnum
from typing import Annotated

from pydantic import Field, model_validator

from dubai_planner.domain.common import DomainModel, Identifier, Money, NonEmpty


class IssueCode(StrEnum):
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    DAY_COUNT_INVALID = "DAY_COUNT_INVALID"
    TIME_OVERLAP = "TIME_OVERLAP"
    DAY_WINDOW_EXCEEDED = "DAY_WINDOW_EXCEEDED"
    TRANSFER_TOO_SHORT = "TRANSFER_TOO_SHORT"
    KNOWN_CLOSURE = "KNOWN_CLOSURE"
    UNSUPPORTED_PLACE = "UNSUPPORTED_PLACE"
    MISSING_COST_BASIS = "MISSING_COST_BASIS"
    COST_TOTAL_MISMATCH = "COST_TOTAL_MISMATCH"
    HARD_CONSTRAINT_UNMET = "HARD_CONSTRAINT_UNMET"
    DUPLICATE_ACTIVITY = "DUPLICATE_ACTIVITY"
    UNKNOWN_HOURS = "UNKNOWN_HOURS"
    ESTIMATED_ROUTE = "ESTIMATED_ROUTE"
    STALE_EVIDENCE = "STALE_EVIDENCE"
    SOFT_PREFERENCE_GAP = "SOFT_PREFERENCE_GAP"
    EVIDENCE_GAP = "EVIDENCE_GAP"
    PRICE_NOT_APPLICABLE = "PRICE_NOT_APPLICABLE"
    UNSUPPORTED_ROUTE = "UNSUPPORTED_ROUTE"


class Severity(StrEnum):
    BLOCKING = "blocking"
    WARNING = "warning"


class ValidationIssue(DomainModel):
    code: IssueCode
    severity: Severity
    message: NonEmpty
    affected_ids: tuple[Identifier, ...] = ()
    suggested_action: NonEmpty | None = None


class ReviewReport(DomainModel):
    passed: bool
    issues: tuple[ValidationIssue, ...] = ()
    checks_performed: tuple[Identifier, ...] = ()
    qualitative_notes: tuple[NonEmpty, ...] = ()

    @model_validator(mode="after")
    def consistent_outcome(self) -> "ReviewReport":
        has_blockers = any(issue.severity == Severity.BLOCKING for issue in self.issues)
        if self.passed == has_blockers:
            raise ValueError("Review pass/fail must agree with its blocking issues")
        return self


class PlanChange(DomainModel):
    description: NonEmpty
    affected_ids: tuple[Identifier, ...] = ()


class RevisionRecord(DomainModel):
    revision: Annotated[int, Field(strict=True, ge=1, le=2)]
    issue_codes: tuple[IssueCode, ...]
    changes: tuple[PlanChange, ...]
    before_total_aed: Money | None = None
    after_total_aed: Money | None = None
    unresolved_issue_codes: tuple[IssueCode, ...] = ()
