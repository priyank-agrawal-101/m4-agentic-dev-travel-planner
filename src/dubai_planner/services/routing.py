"""Pinned route lookup plus disclosed last-mile estimates and supported graph paths."""

from dataclasses import dataclass
from heapq import heappop, heappush

from dubai_planner.adapters.json_catalog import CatalogSnapshot
from dubai_planner.domain.catalog import AccommodationOption, Place, PriceEstimate, RouteEstimate
from dubai_planner.domain.common import DurationRange, Interest, TransportMode
from dubai_planner.domain.errors import RecordNotFoundError
from dubai_planner.domain.evidence import (
    EvidenceKind,
    EvidenceOrigin,
    SourceReference,
)


@dataclass(frozen=True)
class PlanningCatalog:
    snapshot: CatalogSnapshot

    def get_place(self, place_id: str) -> Place:
        return self.snapshot.get_place(place_id)

    def get_price(self, price_id: str) -> PriceEstimate:
        return self.snapshot.get_price(price_id)

    def get_source(self, source_id: str) -> SourceReference:
        return self.snapshot.get_source(source_id)

    def area_exists(self, area_id: str) -> bool:
        return self.snapshot.area_exists(area_id)

    def search_places(self, interests: tuple[Interest, ...], limit: int = 20) -> tuple[Place, ...]:
        return self.snapshot.search_places(interests, limit)

    def list_accommodation_options(self) -> tuple[AccommodationOption, ...]:
        return self.snapshot.list_accommodation_options()

    def area(self, location_id: str) -> str:
        if location_id in self.snapshot.areas:
            return location_id
        return self.get_place(location_id).area_id

    def estimate(self, origin_id: str, destination_id: str, mode: TransportMode) -> RouteEstimate:
        if origin_id == destination_id:
            raise RecordNotFoundError("A transit leg must change location")
        origin_area, destination_area = self.area(origin_id), self.area(destination_id)
        try:
            direct = self.snapshot.estimate(origin_id, destination_id, mode)
            if origin_id not in self.snapshot.areas and destination_id not in self.snapshot.areas:
                return direct
        except RecordNotFoundError:
            direct = None
        if origin_area == destination_area:
            if mode != TransportMode.WALKING:
                raise RecordNotFoundError("Local access is supported only as a walking estimate")
            evidence = self.snapshot.areas[origin_area].evidence.model_copy(
                update={
                    "kind": EvidenceKind.CURATED_ESTIMATE,
                    "origin": EvidenceOrigin.MANUAL_ESTIMATE,
                    "estimate_method": (
                        "Same-area last-mile walking allowance: 10–30 minutes, based on the"
                        " pinned named cluster; no entrance coordinates available."
                    ),
                    "assumptions": (
                        (
                            "Estimated local access; confirm actual property/meal location and"
                            " mobility suitability before travel."
                        ),
                    ),
                }
            )
            return RouteEstimate(
                route_id=f"local.{origin_id}.{destination_id}",
                origin_id=origin_id,
                destination_id=destination_id,
                mode=mode,
                duration_minutes=DurationRange(low=10, high=30),
                evidence=evidence,
            )
        base = direct or self.snapshot.estimate(origin_area, destination_area, mode)
        evidence = base.evidence.model_copy(
            update={
                "estimate_method": (
                    "Pinned directional area route plus 10–20 minutes access/egress at"
                    " each endpoint; separate transition buffer remains additional."
                ),
                "assumptions": (
                    *base.evidence.assumptions,
                    (
                        "Door-to-door access is provisional; unknown exact hotel/meal"
                        " locations are not treated as zero distance."
                    ),
                ),
            }
        )
        return RouteEstimate(
            route_id=f"access.{origin_id}.{destination_id}.{mode.value}",
            origin_id=origin_id,
            destination_id=destination_id,
            mode=mode,
            duration_minutes=DurationRange(
                low=base.duration_minutes.low + 10, high=base.duration_minutes.high + 20
            ),
            evidence=evidence,
            price=base.price,
        )

    def path(
        self, origin_id: str, destination_id: str, modes: tuple[TransportMode, ...]
    ) -> tuple[RouteEstimate, ...]:
        if origin_id == destination_id:
            return ()
        origin_area, destination_area = self.area(origin_id), self.area(destination_id)
        if origin_area == destination_area:
            return (self.estimate(origin_id, destination_id, TransportMode.WALKING),)
        queue: list[tuple[int, str, tuple[tuple[str, str, TransportMode], ...]]] = [
            (0, origin_area, ())
        ]
        best: dict[str, int] = {}
        while queue:
            weight, area, edges = heappop(queue)
            if area in best:
                continue
            best[area] = weight
            if area == destination_area:
                return tuple(
                    self.estimate(
                        origin_id if i == 0 else a,
                        destination_id if i == len(edges) - 1 else b,
                        mode,
                    )
                    for i, (a, b, mode) in enumerate(edges)
                )
            for (a, b, mode), route in self.snapshot.routes.items():
                if (
                    a == area
                    and b in self.snapshot.areas
                    and a in self.snapshot.areas
                    and mode in modes
                    and b not in best
                ):
                    heappush(
                        queue,
                        (
                            weight
                            + route.duration_minutes.high
                            + 40
                            + (30 if mode == TransportMode.TAXI else 0),
                            b,
                            (*edges, (a, b, mode)),
                        ),
                    )
        raise RecordNotFoundError(
            f"No supported route from {origin_area} to {destination_area} using permitted modes"
        )
