"""Load once, verify every file, and expose immutable indexed run snapshots."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from pydantic import ValidationError

from dubai_planner.data.schemas import (
    AccommodationRecord,
    AreaRecord,
    DatasetEnvelope,
    DatasetManifest,
    Eligibility,
    PlaceRecord,
    PriceRecord,
    RouteRecord,
    SourceRecord,
    TransportFareRecord,
)
from dubai_planner.data.validation import validate_records
from dubai_planner.domain.catalog import AccommodationOption, Place, PriceEstimate, RouteEstimate
from dubai_planner.domain.common import DomainModel, Interest, TransportMode
from dubai_planner.domain.errors import DatasetValidationError, RecordNotFoundError


def _lookup[T: DomainModel](index: Mapping[str, T], key: str, label: str) -> T:
    try:
        return index[key]
    except KeyError as error:
        raise RecordNotFoundError(f"{label} not found in pinned catalog: {key}") from error


@dataclass(frozen=True)
class CatalogSnapshot:
    snapshot_id: str
    manifest: DatasetManifest
    areas: Mapping[str, AreaRecord]
    places: Mapping[str, PlaceRecord]
    prices: Mapping[str, PriceRecord]
    sources: Mapping[str, SourceRecord]
    fares: Mapping[str, TransportFareRecord]
    accommodation_records: Mapping[str, AccommodationRecord]
    excluded_places: tuple[PlaceRecord, ...]
    routes: Mapping[tuple[str, str, TransportMode], RouteEstimate]
    _accommodation: tuple[AccommodationOption, ...]
    _interest_ids: Mapping[Interest, frozenset[str]]
    _area_places: Mapping[str, tuple[Place, ...]]
    _ordered_places: tuple[Place, ...]

    @property
    def dataset_version(self) -> str:
        return self.manifest.dataset_version

    def search_places(self, interests: tuple[Interest, ...], limit: int = 20) -> tuple[Place, ...]:
        if not 1 <= limit <= 100:
            raise ValueError("Catalog result limit must be between 1 and 100")
        if not interests:
            return self._ordered_places[:limit]
        ids = set().union(*(self._interest_ids.get(i, frozenset()) for i in interests))
        return tuple(self.places[key] for key in sorted(ids)[:limit])

    def places_in_area(self, area_id: str) -> tuple[Place, ...]:
        _lookup(self.areas, area_id, "Area")
        return self._area_places.get(area_id, ())

    def get_place(self, place_id: str) -> Place:
        return _lookup(self.places, place_id, "Active place")

    def get_price(self, price_id: str) -> PriceEstimate:
        return _lookup(self.prices, price_id, "Price")

    def get_source(self, source_id: str) -> SourceRecord:
        return _lookup(self.sources, source_id, "Source")

    def area_exists(self, area_id: str) -> bool:
        return area_id in self.areas

    def list_accommodation_options(self) -> tuple[AccommodationOption, ...]:
        return self._accommodation

    def estimate(self, origin_id: str, destination_id: str, mode: TransportMode) -> RouteEstimate:
        try:
            return self.routes[(origin_id, destination_id, mode)]
        except KeyError as error:
            raise RecordNotFoundError("No supported directional route in pinned catalog") from error


class JsonCatalog:
    @staticmethod
    def load(path: Path, *, require_seed_coverage: bool = True) -> CatalogSnapshot:
        """A refresh returns a new snapshot; existing runs keep their original data."""
        names = (
            "manifest.json",
            "areas.json",
            "places.json",
            "prices.json",
            "accommodation.json",
            "routes.json",
            "transport_fares.json",
            "sources.json",
        )
        try:
            files = {name: (path / name).read_bytes() for name in names}
        except OSError as error:
            raise DatasetValidationError("Invalid curated dataset: cannot read files") from error
        return JsonCatalog.from_files(files, require_seed_coverage=require_seed_coverage)

    @staticmethod
    def from_files(
        files: Mapping[str, bytes], *, require_seed_coverage: bool = True
    ) -> CatalogSnapshot:
        """Restore a pinned catalog from a durable, checksum-validated file bundle."""
        try:
            manifest_bytes = files["manifest.json"]
            manifest = DatasetManifest.model_validate_json(manifest_bytes)

            def read[T: DomainModel](
                name: str, envelope_type: type[DatasetEnvelope[T]]
            ) -> tuple[T, ...]:
                spec = next(item for item in manifest.files if item.name == name)
                content = files[name]
                if sha256(content).hexdigest() != spec.sha256:
                    raise DatasetValidationError(f"Checksum mismatch: {name}")
                envelope = envelope_type.model_validate_json(content)
                if envelope.dataset_version != manifest.dataset_version:
                    raise DatasetValidationError(f"Dataset version mismatch: {name}")
                if len(envelope.records) != spec.record_count:
                    raise DatasetValidationError(f"Record count mismatch: {name}")
                return envelope.records

            areas = read("areas.json", DatasetEnvelope[AreaRecord])
            places = read("places.json", DatasetEnvelope[PlaceRecord])
            prices = read("prices.json", DatasetEnvelope[PriceRecord])
            accommodation = read("accommodation.json", DatasetEnvelope[AccommodationRecord])
            routes = read("routes.json", DatasetEnvelope[RouteRecord])
            fares = read("transport_fares.json", DatasetEnvelope[TransportFareRecord])
            sources = read("sources.json", DatasetEnvelope[SourceRecord])
            validate_records(
                areas,
                places,
                prices,
                accommodation,
                routes,
                fares,
                sources,
                require_seed_coverage=require_seed_coverage,
            )
        except (KeyError, ValueError, ValidationError) as error:
            raise DatasetValidationError(f"Invalid curated dataset bundle: {error}") from error
        price_index = {p.price_id: p for p in prices}
        active = tuple(
            sorted(
                (p for p in places if p.eligibility == Eligibility.ACTIVE), key=lambda p: p.place_id
            )
        )
        hydrated_accommodation = tuple(
            AccommodationOption(
                option_id=a.option_id,
                area_id=a.area_id,
                name=a.name,
                nightly_price=price_index[a.nightly_price_id],
                max_guests_per_room=a.max_guests_per_room,
                fee_assumptions=a.fee_assumptions,
            )
            for a in accommodation
        )
        hydrated_routes = tuple(
            RouteEstimate(
                route_id=r.route_id,
                origin_id=r.origin_id,
                destination_id=r.destination_id,
                mode=r.mode,
                duration_minutes=r.duration_minutes,
                evidence=r.evidence,
                price=price_index[r.price_id] if r.price_id else None,
            )
            for r in routes
        )
        return CatalogSnapshot(
            snapshot_id=sha256(manifest_bytes).hexdigest(),
            manifest=manifest,
            areas=MappingProxyType({a.area_id: a for a in areas}),
            places=MappingProxyType({p.place_id: p for p in active}),
            prices=MappingProxyType(price_index),
            sources=MappingProxyType({s.source_id: s for s in sources}),
            fares=MappingProxyType({f.fare_id: f for f in fares}),
            accommodation_records=MappingProxyType({a.option_id: a for a in accommodation}),
            excluded_places=tuple(p for p in places if p.eligibility != Eligibility.ACTIVE),
            routes=MappingProxyType(
                {(r.origin_id, r.destination_id, r.mode): r for r in hydrated_routes}
            ),
            _accommodation=hydrated_accommodation,
            _interest_ids=MappingProxyType(
                {i: frozenset(p.place_id for p in active if i in p.interests) for i in Interest}
            ),
            _area_places=MappingProxyType(
                {a.area_id: tuple(p for p in active if p.area_id == a.area_id) for a in areas}
            ),
            _ordered_places=active,
        )
