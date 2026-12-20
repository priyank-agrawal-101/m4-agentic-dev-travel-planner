"""Reject broken references and unsupported active records before publication."""

from collections.abc import Iterable, Mapping

from dubai_planner.data.schemas import (
    AccommodationRecord,
    AreaRecord,
    Eligibility,
    PlaceRecord,
    PriceRecord,
    RouteRecord,
    SourceRecord,
    TransportFareRecord,
)
from dubai_planner.domain.catalog import PlaceCategory
from dubai_planner.domain.common import CostBasis, CostCategory, Interest, TransportMode
from dubai_planner.domain.errors import DatasetValidationError
from dubai_planner.domain.evidence import EvidenceKind, EvidenceMetadata, EvidenceReviewStatus


def unique_index[T](records: Iterable[T], field: str) -> dict[str, T]:
    result: dict[str, T] = {}
    for record in records:
        key: str = getattr(record, field)
        if key in result:
            raise DatasetValidationError(f"Duplicate {field}: {key}")
        result[key] = record
    return result


def require_reference(key: str, index: Mapping[str, object], owner: str) -> None:
    if key not in index:
        raise DatasetValidationError(f"Unresolved reference {key} on {owner}")


def validate_evidence(
    evidence: EvidenceMetadata,
    sources: Mapping[str, SourceRecord],
    owner: str,
    *,
    active: bool = True,
) -> None:
    for source_id in evidence.source_ids:
        require_reference(source_id, sources, owner)
    if not active:
        return
    if evidence.review_status == EvidenceReviewStatus.UNVERIFIED:
        raise DatasetValidationError(f"Unverified active evidence on {owner}")
    if evidence.last_reviewed_at is None:
        raise DatasetValidationError(f"Missing review date on {owner}")
    if evidence.kind in (EvidenceKind.PRIMARY_SOURCE, EvidenceKind.API_DERIVED):
        if evidence.retrieved_at is None:
            raise DatasetValidationError(f"Missing retrieval date on {owner}")
        for source_id in evidence.source_ids:
            source = sources[source_id]
            if source.retrieved_at is None or not source.license_or_usage_note:
                raise DatasetValidationError(f"Missing source lineage/usage on {source_id}")
    elif not evidence.estimate_method or not evidence.assumptions:
        raise DatasetValidationError(f"Unsupported active estimate on {owner}")


def validate_records(
    areas: tuple[AreaRecord, ...],
    places: tuple[PlaceRecord, ...],
    prices: tuple[PriceRecord, ...],
    accommodation: tuple[AccommodationRecord, ...],
    routes: tuple[RouteRecord, ...],
    fares: tuple[TransportFareRecord, ...],
    sources: tuple[SourceRecord, ...],
    *,
    require_seed_coverage: bool = True,
) -> None:
    area_index = unique_index(areas, "area_id")
    place_index = unique_index(places, "place_id")
    price_index = unique_index(prices, "price_id")
    source_index = unique_index(sources, "source_id")
    unique_index(accommodation, "option_id")
    unique_index(routes, "route_id")
    unique_index(fares, "fare_id")
    active_places = tuple(p for p in places if p.eligibility == Eligibility.ACTIVE)
    endpoint_index: dict[str, object] = {**area_index, **{p.place_id: p for p in active_places}}
    if set(area_index).intersection(place_index):
        raise DatasetValidationError("Area and place IDs must be unambiguous route endpoints")
    for area in areas:
        validate_evidence(area.evidence, source_index, area.area_id)
    for price in prices:
        validate_evidence(price.evidence, source_index, price.price_id)
        if price.applicability is None:
            raise DatasetValidationError(f"Missing product applicability on {price.price_id}")
    for place in places:
        require_reference(place.area_id, area_index, place.place_id)
        active = place.eligibility == Eligibility.ACTIVE
        validate_evidence(place.evidence, source_index, place.place_id, active=active)
        if active and not place.price_ids:
            raise DatasetValidationError(
                f"Missing price, including sourced free access: {place.place_id}"
            )
        if len(place.price_ids) != len(set(place.price_ids)):
            raise DatasetValidationError(f"Duplicate price references on {place.place_id}")
        for price_id in place.price_ids:
            require_reference(price_id, price_index, place.place_id)
            price = price_index[price_id]
            expected = (
                CostCategory.FOOD
                if place.category == PlaceCategory.RESTAURANT
                else CostCategory.ACTIVITIES
            )
            if price.category != expected:
                raise DatasetValidationError(f"Wrong price category on {place.place_id}")
            allowed = (
                (CostBasis.PER_MEAL, CostBasis.PER_PERSON)
                if expected == CostCategory.FOOD
                else (CostBasis.PER_PERSON, CostBasis.PER_GROUP)
            )
            if price.basis not in allowed:
                raise DatasetValidationError(f"Wrong cost unit on {place.place_id}")
        if place.opening_hours:
            validate_evidence(
                place.opening_hours.evidence, source_index, place.place_id, active=active
            )
            exceptions = sorted(place.opening_hours.date_exceptions, key=lambda e: e.start_date)
            for exception in exceptions:
                validate_evidence(exception.evidence, source_index, place.place_id, active=active)
            for first, second in zip(exceptions, exceptions[1:], strict=False):
                if second.start_date <= first.end_date:
                    raise DatasetValidationError(
                        f"Overlapping availability exceptions on {place.place_id}"
                    )
    for option in accommodation:
        require_reference(option.area_id, area_index, option.option_id)
        require_reference(option.nightly_price_id, price_index, option.option_id)
        price = price_index[option.nightly_price_id]
        if price.basis != CostBasis.PER_ROOM_NIGHT or price.category != CostCategory.ACCOMMODATION:
            raise DatasetValidationError(
                f"Accommodation must use room-night prices: {option.option_id}"
            )
        if (
            not price.applicability
            or price.applicability.max_guests_per_room != option.max_guests_per_room
        ):
            raise DatasetValidationError(f"Room occupancy mismatch on {option.option_id}")
        if price.applicability.fees_included is not True and not option.fee_price_ids:
            raise DatasetValidationError(f"Missing explicit fee allowance on {option.option_id}")
        if len(option.fee_price_ids) != len(set(option.fee_price_ids)):
            raise DatasetValidationError(f"Duplicate mandatory fees on {option.option_id}")
        for fee_id in option.fee_price_ids:
            require_reference(fee_id, price_index, option.option_id)
            if (
                price_index[fee_id].category != CostCategory.FEES
                or price_index[fee_id].basis != CostBasis.PER_ROOM_NIGHT
            ):
                raise DatasetValidationError(f"Wrong room-night fee unit on {option.option_id}")
    route_keys = set()
    for route in routes:
        for endpoint in (route.origin_id, route.destination_id):
            require_reference(endpoint, endpoint_index, route.route_id)
        key = (route.origin_id, route.destination_id, route.mode)
        if key in route_keys or route.origin_id == route.destination_id:
            raise DatasetValidationError(f"Duplicate or self route on {route.route_id}")
        route_keys.add(key)
        validate_evidence(route.evidence, source_index, route.route_id)
        if route.duration_minutes.high == 0:
            raise DatasetValidationError(f"Zero-duration route on {route.route_id}")
        if route.mode != TransportMode.WALKING and route.price_id is None:
            raise DatasetValidationError(f"Missing paid route price on {route.route_id}")
        if route.price_id:
            require_reference(route.price_id, price_index, route.route_id)
            price = price_index[route.price_id]
            basis = (
                CostBasis.PER_VEHICLE if route.mode == TransportMode.TAXI else CostBasis.PER_PERSON
            )
            if price.category != CostCategory.TRANSPORT or price.basis != basis:
                raise DatasetValidationError(f"Wrong transport price unit on {route.route_id}")
    for fare in fares:
        validate_evidence(fare.evidence, source_index, fare.fare_id)
        for fare_price_id in (fare.price_id, fare.acquisition_price_id):
            if fare_price_id:
                require_reference(fare_price_id, price_index, fare.fare_id)
                if (
                    price_index[fare_price_id].category != CostCategory.TRANSPORT
                    or price_index[fare_price_id].basis != CostBasis.PER_PERSON
                ):
                    raise DatasetValidationError(f"Wrong fare unit on {fare.fare_id}")
        if fare.cash_purchase_aed is not None:
            if fare.acquisition_price_id is None:
                raise DatasetValidationError(
                    f"Cash purchase needs acquisition price: {fare.fare_id}"
                )
            acquisition = price_index[fare.acquisition_price_id].amount
            expense = fare.cash_purchase_aed - fare.included_credit_aed
            if not acquisition.low <= expense <= acquisition.high:
                raise DatasetValidationError(f"Card cash/credit does not reconcile: {fare.fare_id}")
        elif fare.included_credit_aed:
            raise DatasetValidationError(f"Stored credit needs a cash purchase: {fare.fare_id}")
    if require_seed_coverage:
        attractions = tuple(p for p in active_places if p.category != PlaceCategory.RESTAURANT)
        food = tuple(p for p in prices if p.category == CostCategory.FOOD)
        stay_areas = {a.area_id for a in accommodation}
        interests = {interest for p in active_places for interest in p.interests}
        if len(attractions) < 10 or len(food) < 6 or len(stay_areas) < 4 or len(routes) < 20:
            raise DatasetValidationError(
                "Seed needs 10 attractions, 6 food inputs, 4 stay areas, and 20 routes"
            )
        if not {Interest.CULTURE, Interest.LOCAL_FOOD, Interest.BEACHES}.issubset(interests):
            raise DatasetValidationError("Seed is missing required interest coverage")
        if not any(p.category == CostCategory.ACTIVITIES and p.amount.high == 0 for p in prices):
            raise DatasetValidationError("Seed needs supported free alternatives")
