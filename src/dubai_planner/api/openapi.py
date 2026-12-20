"""Export the actual FastAPI surface without opening storage or constructing providers."""

from dubai_planner.api.app import create_app


def build_openapi_contract() -> dict[str, object]:
    return create_app().openapi()
