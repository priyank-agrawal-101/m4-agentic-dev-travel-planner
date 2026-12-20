"""Narrow provider boundaries used by planning services and test doubles."""

from typing import Protocol, TypeVar

from pydantic import BaseModel

from dubai_planner.domain.catalog import AccommodationOption, Place, PriceEstimate, RouteEstimate
from dubai_planner.domain.common import Interest, TransportMode
from dubai_planner.domain.evidence import SourceReference

ResponseT = TypeVar("ResponseT", bound=BaseModel)


class StructuredModelClient(Protocol):
    def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
        """Return a validated structured result or raise a project-owned error."""
        ...


class PlaceCatalog(Protocol):
    def search_places(
        self, interests: tuple[Interest, ...], limit: int = 20
    ) -> tuple[Place, ...]: ...

    def get_place(self, place_id: str) -> Place: ...

    def list_accommodation_options(self) -> tuple[AccommodationOption, ...]: ...

    def get_price(self, price_id: str) -> PriceEstimate: ...


class RouteEstimator(Protocol):
    def estimate(
        self, origin_id: str, destination_id: str, mode: TransportMode
    ) -> RouteEstimate: ...


class ReviewCatalog(PlaceCatalog, RouteEstimator, Protocol):
    def get_source(self, source_id: str) -> SourceReference: ...

    def area_exists(self, area_id: str) -> bool: ...
