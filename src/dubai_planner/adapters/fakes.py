"""Deterministic in-memory providers that never make network calls."""

from collections import deque
from collections.abc import Iterable, Mapping
from copy import deepcopy
from itertools import islice

from pydantic import ValidationError

from dubai_planner.domain.catalog import AccommodationOption, Place, PriceEstimate, RouteEstimate
from dubai_planner.domain.common import Interest, TransportMode
from dubai_planner.domain.errors import (
    DatasetValidationError,
    ModelOutputError,
    ProviderUnavailableError,
    RecordNotFoundError,
)
from dubai_planner.domain.ports import ResponseT


class FakeStructuredModelClient:
    def __init__(self, responses: Iterable[Mapping[str, object]]) -> None:
        self._responses = deque(deepcopy(dict(response)) for response in responses)
        self.call_count = 0

    def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
        self.call_count += 1
        if not prompt.strip():
            raise ModelOutputError("A structured generation request needs a prompt")
        if not self._responses:
            raise ProviderUnavailableError("No scripted fixture responses remain")
        response = self._responses.popleft()
        try:
            return response_model.model_validate(response)
        except ValidationError as error:
            raise ModelOutputError("Scripted response failed the requested schema") from error


class FakePlaceCatalog:
    def __init__(
        self,
        places: Iterable[Place] = (),
        accommodation: Iterable[AccommodationOption] = (),
        prices: Iterable[PriceEstimate] = (),
    ) -> None:
        place_items = tuple(places)
        price_items = tuple(prices)
        self._places = {item.place_id: item for item in place_items}
        self._prices = {item.price_id: item for item in price_items}
        self._accommodation = tuple(accommodation)
        if len(self._places) != len(place_items) or len(self._prices) != len(price_items):
            raise DatasetValidationError("Fixture catalog IDs must be unique")

    def search_places(self, interests: tuple[Interest, ...], limit: int = 20) -> tuple[Place, ...]:
        if not 1 <= limit <= 100:
            raise ValueError("Catalog result limit must be between 1 and 100")
        matches = (
            item
            for item in sorted(self._places.values(), key=lambda item: item.place_id)
            if not interests or set(item.interests).intersection(interests)
        )
        return tuple(islice(matches, limit))

    def get_place(self, place_id: str) -> Place:
        try:
            return self._places[place_id]
        except KeyError as error:
            raise RecordNotFoundError(f"Place not found: {place_id}") from error

    def list_accommodation_options(self) -> tuple[AccommodationOption, ...]:
        return self._accommodation

    def get_price(self, price_id: str) -> PriceEstimate:
        try:
            return self._prices[price_id]
        except KeyError as error:
            raise RecordNotFoundError(f"Price not found: {price_id}") from error


class FakeRouteEstimator:
    def __init__(self, routes: Iterable[RouteEstimate] = ()) -> None:
        items = tuple(routes)
        self._routes = {(item.origin_id, item.destination_id, item.mode): item for item in items}
        if len(self._routes) != len(items):
            raise DatasetValidationError("Fixture routes must have unique directional mode keys")

    def estimate(self, origin_id: str, destination_id: str, mode: TransportMode) -> RouteEstimate:
        try:
            return self._routes[(origin_id, destination_id, mode)]
        except KeyError as error:
            raise RecordNotFoundError("No supported fixture route for the requested leg") from error
