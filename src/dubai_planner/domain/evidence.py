"""Provenance and confidence are distinct from acquisition method."""

from datetime import date
from enum import StrEnum

from pydantic import AwareDatetime, HttpUrl, model_validator

from dubai_planner.domain.common import DomainModel, Identifier, NonEmpty


class EvidenceKind(StrEnum):
    PRIMARY_SOURCE = "primary_source"
    API_DERIVED = "api_derived"
    CURATED_ESTIMATE = "curated_estimate"
    ASSUMED = "assumed"


class EvidenceOrigin(StrEnum):
    OFFICIAL_PAGE = "official_page"
    OPEN_DATASET = "open_dataset"
    API = "api"
    MANUAL_ESTIMATE = "manual_estimate"
    USER_PROVIDED = "user_provided"


class FreshnessStatus(StrEnum):
    CURRENT = "current"
    STALE = "stale"
    UNKNOWN = "unknown"


class EvidenceReviewStatus(StrEnum):
    REVIEWED = "reviewed"
    PROVISIONAL = "provisional"
    UNVERIFIED = "unverified"


class SourceReference(DomainModel):
    source_id: Identifier
    publisher: NonEmpty
    origin: EvidenceOrigin
    url: HttpUrl | None = None
    retrieved_at: AwareDatetime | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    license_or_usage_note: NonEmpty | None = None

    @model_validator(mode="after")
    def effective_range(self) -> "SourceReference":
        if (
            self.effective_from is not None
            and self.effective_to is not None
            and self.effective_from > self.effective_to
        ):
            raise ValueError("Source effective dates must be ordered")
        return self


class EvidenceMetadata(DomainModel):
    kind: EvidenceKind
    origin: EvidenceOrigin
    source_ids: tuple[Identifier, ...] = ()
    retrieved_at: AwareDatetime | None = None
    last_reviewed_at: AwareDatetime | None = None
    freshness: FreshnessStatus = FreshnessStatus.UNKNOWN
    review_status: EvidenceReviewStatus = EvidenceReviewStatus.UNVERIFIED
    estimate_method: NonEmpty | None = None
    assumptions: tuple[NonEmpty, ...] = ()

    @model_validator(mode="after")
    def documented(self) -> "EvidenceMetadata":
        if self.kind in (EvidenceKind.PRIMARY_SOURCE, EvidenceKind.API_DERIVED):
            if not self.source_ids:
                raise ValueError("Sourced or API-derived facts need source IDs")
        if self.kind == EvidenceKind.CURATED_ESTIMATE and self.estimate_method is None:
            raise ValueError("Curated estimates need a documented method")
        if self.kind == EvidenceKind.ASSUMED and not self.assumptions:
            raise ValueError("Assumed values need explicit assumptions")
        return self


class EvidenceValue[T](DomainModel):
    value: T
    evidence: EvidenceMetadata
