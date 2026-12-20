"""Construct days with priced meals, rest, supported transfers and stay-area access."""

from dataclasses import dataclass, field
from datetime import date, time

from dubai_planner.domain.budget import make_cost_line
from dubai_planner.domain.catalog import Place, PriceEstimate
from dubai_planner.domain.common import CostCategory
from dubai_planner.domain.errors import RecordNotFoundError
from dubai_planner.domain.itinerary import CostLine, ScheduledStop, StopRole, TransitLeg
from dubai_planner.domain.review import ValidationIssue
from dubai_planner.services.requirements import NormalizedRequirements
from dubai_planner.services.routing import PlanningCatalog
from dubai_planner.services.selection import applicable_price


def minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def local_time(value: int) -> time:
    return time(value // 60, value % 60)


def opening_start(place: Place, day_date: date | None, earliest: int, duration: int) -> int | None:
    hours = place.opening_hours
    if hours is None:
        return earliest
    if day_date:
        for exception in hours.date_exceptions:
            if exception.start_date <= day_date <= exception.end_date:
                if exception.closed:
                    return None
                assert exception.window
                start = max(earliest, minutes(exception.window.start))
                return start if start + duration <= minutes(exception.window.end) else None
    windows = tuple(w for w in hours.weekly if day_date is None or w.weekday == day_date.weekday())
    choices = [
        max(earliest, minutes(w.start))
        for w in windows
        if max(earliest, minutes(w.start)) + duration <= minutes(w.end)
    ]
    return min(choices) if choices else None


@dataclass
class DayBuilder:
    catalog: PlanningCatalog
    normalized: NormalizedRequirements
    day: int
    base_area: str
    buffer: int
    start: int
    end: int
    stops: list[ScheduledStop] = field(default_factory=list)
    legs: list[TransitLeg] = field(default_factory=list)
    costs: list[CostLine] = field(default_factory=list)
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def clock(self) -> int:
        return minutes(self.stops[-1].end) if self.stops else self.start

    @property
    def location(self) -> str:
        if not self.stops:
            return self.base_area
        stop = self.stops[-1]
        return stop.place_id or stop.area_id or self.base_area

    def append(
        self,
        name: str,
        role: StopRole,
        location: str,
        duration: int,
        *,
        price: PriceEstimate | None = None,
        earliest: int = 0,
        latest: int | None = None,
        place: Place | None = None,
    ) -> bool:
        """Commit stop, connecting legs and costs together only when the insertion fits."""
        try:
            routes = (
                self.catalog.path(self.location, location, self.normalized.modes)
                if self.stops
                else ()
            )
        except RecordNotFoundError:
            return False
        clock = self.clock
        new_stops: list[ScheduledStop] = []
        new_legs: list[TransitLeg] = []
        new_costs: list[CostLine] = []
        previous = self.stops[-1].stop_id if self.stops else None
        for i, route in enumerate(routes):
            leg_start = clock
            clock += route.duration_minutes.high + self.buffer
            if clock + duration > self.end:
                return False
            destination_id = f"d{self.day}.s{len(self.stops) + len(new_stops)}"
            leg_id = f"d{self.day}.leg{len(self.legs) + len(new_legs)}"
            cost_ids: tuple[str, ...] = ()
            if route.price:
                cost = make_cost_line(
                    route.price,
                    cost_line_id=f"{leg_id}.fare",
                    category=CostCategory.TRANSPORT,
                    description=f"{route.mode.value}: {route.origin_id} to {route.destination_id}",
                    travelers=self.normalized.requirements.travelers,
                )
                new_costs.append(cost)
                cost_ids = (cost.cost_line_id,)
            assert previous is not None
            new_legs.append(
                TransitLeg(
                    leg_id=leg_id,
                    origin_stop_id=previous,
                    destination_stop_id=destination_id,
                    estimate=route,
                    start=local_time(leg_start),
                    end=local_time(leg_start + route.duration_minutes.high),
                    cost_line_ids=cost_ids,
                )
            )
            if i < len(routes) - 1:
                new_stops.append(
                    ScheduledStop(
                        stop_id=destination_id,
                        name=f"Transfer in {self.catalog.area(route.destination_id)}",
                        role=StopRole.REST,
                        area_id=route.destination_id,
                        start=local_time(clock),
                        end=local_time(clock + 5),
                        reason="Supported inter-area connection; five-minute transfer pause",
                    )
                )
                clock += 5
                previous = destination_id
        clock = max(clock, earliest)
        if place:
            opened = opening_start(place, self.normalized.dates[self.day - 1], clock, duration)
            if opened is None:
                return False
            clock = opened
        stop_end = clock + duration
        if (
            stop_end > min(self.end, latest if latest is not None else self.end)
            or stop_end >= 24 * 60
        ):
            return False
        cost_ids = ()
        stop_id = f"d{self.day}.s{len(self.stops) + len(new_stops)}"
        if price:
            cost = make_cost_line(
                price,
                cost_line_id=f"{stop_id}.cost",
                category=CostCategory.FOOD if role == StopRole.MEAL else CostCategory.ACTIVITIES,
                description=name,
                travelers=self.normalized.requirements.travelers,
            )
            new_costs.append(cost)
            cost_ids = (cost.cost_line_id,)
        new_stops.append(
            ScheduledStop(
                stop_id=stop_id,
                name=name,
                role=role,
                place_id=place.place_id if place else None,
                area_id=self.catalog.area(location),
                start=local_time(clock),
                end=local_time(stop_end),
                cost_line_ids=cost_ids,
                reason="Source-backed venue"
                if place
                else "Area-level planning location; exact property/vendor not established",
            )
        )
        self.stops.extend(new_stops)
        self.legs.extend(new_legs)
        self.costs.extend(new_costs)
        return True

    def meal(self, kind: str, *, restaurant: Place | None = None, economical: bool = True) -> bool:
        label = {
            "breakfast": "breakfast_simple" if economical else "breakfast_full",
            "lunch": "lunch_light" if economical else "lunch_full",
            "dinner": "dinner_simple" if economical else "dinner_full",
        }[kind]
        price = (
            applicable_price(self.catalog, restaurant, self.normalized.dates[self.day - 1])
            if restaurant
            else self.catalog.get_price("meal_" + label)
        )
        earliest = {"breakfast": self.start, "lunch": 12 * 60, "dinner": 17 * 60 + 30}[kind]
        latest_start = {"breakfast": 11 * 60, "lunch": 15 * 60, "dinner": 21 * 60}[kind]
        duration = 45 if restaurant else 30
        return self.append(
            restaurant.name if restaurant else f"{kind.title()} allowance",
            StopRole.MEAL,
            restaurant.place_id if restaurant else self.catalog.area(self.location),
            duration,
            price=price,
            earliest=earliest,
            # Default meal windows limit the start, while append still enforces the
            # full meal duration, venue hours and the user's arrival/departure window.
            latest=latest_start + duration,
            place=restaurant,
        )
