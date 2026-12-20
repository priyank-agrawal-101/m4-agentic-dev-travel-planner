"""Application-owned error classes; transport mapping belongs at entrypoints."""

from enum import StrEnum

from dubai_planner.domain.common import DomainModel, NonEmpty


class ErrorCode(StrEnum):
    INVALID_CONFIGURATION = "invalid_configuration"
    INVALID_INPUT = "invalid_input"
    DATASET_INVALID = "dataset_invalid"
    RECORD_NOT_FOUND = "record_not_found"
    MODEL_OUTPUT_INVALID = "model_output_invalid"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    EXECUTION_LIMIT = "execution_limit"
    UNSUPPORTED_REQUEST = "unsupported_request"
    CONFLICT = "conflict"
    ACCESS_DENIED = "access_denied"
    BACKEND_UNAVAILABLE = "backend_unavailable"


class ConflictError(Exception):
    """An idempotency key or run version conflicts with stored input."""


class AccessDeniedError(Exception):
    """The trusted proxy identity could not be verified."""


class RateLimitError(Exception):
    """The anonymous session has exhausted its generation allowance."""


class PlannerError(Exception):
    code: ErrorCode


class ConfigurationError(PlannerError):
    code = ErrorCode.INVALID_CONFIGURATION


class DatasetValidationError(PlannerError):
    code = ErrorCode.DATASET_INVALID


class RecordNotFoundError(PlannerError):
    code = ErrorCode.RECORD_NOT_FOUND


class ModelOutputError(PlannerError):
    code = ErrorCode.MODEL_OUTPUT_INVALID


class ProviderUnavailableError(PlannerError):
    code = ErrorCode.PROVIDER_UNAVAILABLE


class ProviderDegradedError(ProviderUnavailableError):
    """Known degraded deployments should not receive immediate retries."""


class ExecutionLimitError(PlannerError):
    code = ErrorCode.EXECUTION_LIMIT


class FailureDetail(DomainModel):
    code: ErrorCode
    message: NonEmpty
