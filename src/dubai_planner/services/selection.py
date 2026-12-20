"""Grounded candidate ranking, lower-cost alternatives and geographical day groups."""

from datetime import date

from dubai_planner.domain.catalog import AccommodationOption, Place, PlaceCategory, PriceEstimate
from dubai_planner.domain.common import Interest
from dubai_planner.domain.errors import RecordNotFoundError
from dubai_planner.services.requirements import NormalizedRequirements
from dubai_planner.services.routing import PlanningCatalog


def applicable_price(
    catalog: PlanningCatalog, place: Place, day_date: date | None
) -> PriceEstimate:
    prices = []
    for key in place.price_ids:
        price = catalog.get_price(key)
        scope = price.applicability
        if (
            day_date
            and scope
            and (
                (scope.valid_from and day_date < scope.valid_from)
                or (scope.valid_to and day_date > scope.valid_to)
            )
        ):
            continue
        prices.append(price)
    if not prices:
        raise RecordNotFoundError(f"No applicable price for {place.place_id}")
    return min(prices, key=lambda p: (p.amount.high, p.price_id))


def ranked_places(
    catalog: PlanningCatalog, normalized: NormalizedRequirements, *, economical: bool
) -> tuple[Place, ...]:
    req = normalized.requirements
    ids = normalized.options.candidate_ids
    places = (
        tuple(catalog.get_place(key) for key in ids)
        if ids is not None
        else catalog.search_places((), limit=100)
    )
    places = tuple(p for p in places if p.place_id not in normalized.excluded_ids)
    if economical and ids is None:
        places = tuple(
            p
            for p in places
            if p.place_id in normalized.required_ids
            or p.category == PlaceCategory.RESTAURANT
            or applicable_price(catalog, p, None).amount.high == 0
        )

    def score(p: Place) -> tuple[int, int, str]:
        interest = len(set(p.interests).intersection(req.interests))
        required = p.place_id in normalized.required_ids
        return (
            -int(required) * 100 - interest,
            -int(p.category == PlaceCategory.BEACH and Interest.BEACHES in req.interests),
            p.place_id,
        )

    return tuple(sorted(places, key=score))


def complete_candidate_ids(
    catalog: PlanningCatalog,
    normalized: NormalizedRequirements,
    candidate_ids: tuple[str, ...],
) -> tuple[str, ...]:
    """Fill an undersized model shortlist from the same permitted catalog pool."""
    ids = list(dict.fromkeys(candidate_ids))
    selected = tuple(catalog.get_place(key) for key in ids if key not in normalized.excluded_ids)
    attractions = sum(p.category != PlaceCategory.RESTAURANT for p in selected)
    needs_meal = Interest.LOCAL_FOOD in normalized.requirements.interests and not any(
        p.category == PlaceCategory.RESTAURANT for p in selected
    )
    alternatives = []
    for place in ranked_places(catalog, normalized, economical=False):
        if place.place_id in ids:
            continue
        try:
            high = applicable_price(catalog, place, None).amount.high
        except RecordNotFoundError:
            continue
        alternatives.append((high, place.place_id, place))
    # Prefer inexpensive additions; schedule/budget review still decides feasibility.
    for _, key, place in sorted(alternatives, key=lambda item: (item[0], item[1])):
        if place.category == PlaceCategory.RESTAURANT:
            if needs_meal:
                ids.append(key)
                needs_meal = False
        elif attractions < normalized.requirements.duration_days:
            ids.append(key)
            attractions += 1
    return tuple(ids)


def day_groups(
    places: tuple[Place, ...], normalized: NormalizedRequirements
) -> tuple[tuple[Place, ...], ...]:
    attractions = tuple(p for p in places if p.category != PlaceCategory.RESTAURANT)
    grouped: dict[tuple[str, bool], list[Place]] = {}
    for p in attractions:
        grouped.setdefault((p.area_id, p.category == PlaceCategory.BEACH), []).append(p)
    groups = list(grouped.values())
    days = normalized.requirements.duration_days
    # Split the largest cluster when extra days are available; never repeat attractions.
    while len(groups) < days and any(len(group) > 1 for group in groups):
        largest = max(range(len(groups)), key=lambda i: len(groups[i]))
        groups.insert(largest + 1, [groups[largest].pop()])
    if len(groups) > days:
        groups = groups[:days]
    cap = {"relaxed": 2, "balanced": 3, "active": 4}[normalized.requirements.pace.value]
    return tuple(tuple(group[:cap]) for group in groups) + ((),) * max(0, days - len(groups))


def accommodation_options(
    catalog: PlanningCatalog, normalized: NormalizedRequirements
) -> tuple[AccommodationOption, ...]:
    options = catalog.list_accommodation_options()
    area = normalized.options.accommodation_area_id
    preference = (
        (normalized.requirements.accommodation_preference or "").casefold().replace(" ", "_")
    )
    if area:
        options = tuple(o for o in options if o.area_id == area)
    elif preference in catalog.snapshot.areas:
        options = tuple(o for o in options if o.area_id == preference)

    def applicable(option: AccommodationOption) -> bool:
        scope = option.nightly_price.applicability
        for day_date in normalized.dates[: normalized.nights]:
            if (
                day_date
                and scope
                and (
                    (scope.valid_from and day_date < scope.valid_from)
                    or (scope.valid_to and day_date > scope.valid_to)
                )
            ):
                return False
        return True

    options = tuple(option for option in options if applicable(option))

    def key(option: AccommodationOption) -> tuple[float, str]:
        fees = catalog.snapshot.accommodation_records[option.option_id].fee_price_ids
        amount = option.nightly_price.amount.high + sum(
            catalog.get_price(k).amount.high for k in fees
        )
        return (float(amount), option.option_id)

    return tuple(sorted(options, key=key))
