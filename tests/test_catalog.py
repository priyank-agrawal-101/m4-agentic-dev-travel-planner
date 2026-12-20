import json
import shutil
from dataclasses import FrozenInstanceError
from hashlib import sha256
from pathlib import Path

import pytest
from pydantic import ValidationError

from dubai_planner.adapters.json_catalog import CatalogSnapshot, JsonCatalog
from dubai_planner.domain.common import Interest, TransportMode
from dubai_planner.domain.errors import DatasetValidationError, RecordNotFoundError

SEED = Path(__file__).resolve().parents[1] / "data/curated"


@pytest.fixture
def dataset(tmp_path: Path) -> Path:
    return Path(shutil.copytree(SEED, tmp_path / "curated"))


@pytest.fixture
def catalog() -> CatalogSnapshot:
    return JsonCatalog.load(SEED)


def edit_records(path: Path, name: str, edit: object) -> None:
    # Tests republish hashes to exercise reference validation separately from corruption.
    from collections.abc import Callable
    from typing import cast

    file = path / name
    payload = json.loads(file.read_text())
    cast(Callable[[list[dict[str, object]]], None], edit)(payload["records"])
    file.write_text(json.dumps(payload))
    manifest_file = path / "manifest.json"
    manifest = json.loads(manifest_file.read_text())
    for spec in manifest["files"]:
        if spec["name"] == name:
            spec["record_count"] = len(payload["records"])
            spec["sha256"] = sha256(file.read_bytes()).hexdigest()
    manifest_file.write_text(json.dumps(manifest))


def test_seed_resolves_prices_fares_stays_and_required_interests(catalog: CatalogSnapshot) -> None:
    assert len(catalog.places) == 11
    assert len(catalog.routes) == 28
    assert len(catalog.list_accommodation_options()) == 4
    assert catalog.get_price("entry_kite_beach").amount.high == 0
    for interest in (Interest.CULTURE, Interest.LOCAL_FOOD, Interest.BEACHES):
        assert catalog.search_places((interest,))
    assert catalog.list_accommodation_options()[0].nightly_price is catalog.prices["room_bur_dubai"]


def test_indexes_are_bounded_deterministic_and_immutable(catalog: CatalogSnapshot) -> None:
    assert all(p.area_id == "downtown" for p in catalog.places_in_area("downtown"))
    assert len(catalog.search_places((), limit=3)) == 3
    assert tuple(p.place_id for p in catalog.search_places((Interest.CULTURE,))) == tuple(
        sorted(p.place_id for p in catalog.places.values() if Interest.CULTURE in p.interests)
    )
    with pytest.raises(ValueError):
        catalog.search_places((), limit=101)
    with pytest.raises(TypeError):
        catalog.places["new"] = catalog.places["al_fahidi"]
    with pytest.raises(FrozenInstanceError):
        catalog.snapshot_id = "changed"
    with pytest.raises(ValidationError):
        catalog.get_place("al_fahidi").name = "changed"


def test_suspended_and_discovery_only_places_are_never_returned(catalog: CatalogSnapshot) -> None:
    for place_id in ("museum_future", "dubai_frame"):
        with pytest.raises(RecordNotFoundError):
            catalog.get_place(place_id)
    assert len(catalog.excluded_places) == 2


def test_routes_are_directional_mode_specific_and_never_guessed(catalog: CatalogSnapshot) -> None:
    forward = catalog.estimate("al_fahidi", "al_seef", TransportMode.WALKING)
    reverse = catalog.estimate("al_seef", "al_fahidi", TransportMode.WALKING)
    assert forward.route_id != reverse.route_id
    with pytest.raises(RecordNotFoundError):
        catalog.estimate("al_fahidi", "al_seef", TransportMode.TAXI)


def test_snapshot_never_rereads_files_and_refresh_is_explicit(dataset: Path) -> None:
    before = JsonCatalog.load(dataset)
    edit_records(dataset, "places.json", lambda r: r[0].update(name="Revised display name"))
    after = JsonCatalog.load(dataset)
    shutil.rmtree(dataset)
    assert before.get_place("al_fahidi").name != after.get_place("al_fahidi").name
    assert before.snapshot_id != after.snapshot_id
    assert before.get_price("entry_al_fahidi").amount.high == 0


def test_corruption_and_missing_file_fail_closed(dataset: Path) -> None:
    (dataset / "prices.json").write_text("[]")
    with pytest.raises(DatasetValidationError, match="Checksum"):
        JsonCatalog.load(dataset)
    (dataset / "prices.json").unlink()
    with pytest.raises(DatasetValidationError, match="Invalid curated"):
        JsonCatalog.load(dataset)


@pytest.mark.parametrize(
    "file,field",
    [
        ("areas.json", "area_id"),
        ("places.json", "place_id"),
        ("prices.json", "price_id"),
        ("sources.json", "source_id"),
        ("accommodation.json", "option_id"),
        ("routes.json", "route_id"),
        ("transport_fares.json", "fare_id"),
    ],
)
def test_duplicate_master_ids_are_rejected(dataset: Path, file: str, field: str) -> None:
    edit_records(dataset, file, lambda r: r.append(r[0].copy()))
    with pytest.raises(DatasetValidationError, match=f"Duplicate {field}"):
        JsonCatalog.load(dataset)


@pytest.mark.parametrize(
    "file,field",
    [
        ("places.json", "area_id"),
        ("accommodation.json", "nightly_price_id"),
        ("routes.json", "origin_id"),
        ("transport_fares.json", "price_id"),
    ],
)
def test_dangling_references_are_rejected(dataset: Path, file: str, field: str) -> None:
    edit_records(dataset, file, lambda r: r[0].update({field: "missing"}))
    with pytest.raises(DatasetValidationError, match="Unresolved"):
        JsonCatalog.load(dataset)


def test_unsupported_active_evidence_and_missing_prices_are_rejected(dataset: Path) -> None:
    edit_records(dataset, "places.json", lambda r: r[0].update(price_ids=[]))
    with pytest.raises(DatasetValidationError, match="Missing price"):
        JsonCatalog.load(dataset)


def test_unreviewed_evidence_is_not_activated(dataset: Path) -> None:
    def edit(records: list[dict[str, object]]) -> None:
        records[0]["evidence"]["review_status"] = "unverified"

    edit_records(dataset, "places.json", edit)
    with pytest.raises(DatasetValidationError, match="Unverified"):
        JsonCatalog.load(dataset)


def test_unknown_price_is_not_free(dataset: Path) -> None:
    def edit(records: list[dict[str, object]]) -> None:
        records[0]["amount"]["high"] = None

    edit_records(dataset, "prices.json", edit)
    with pytest.raises(DatasetValidationError):
        JsonCatalog.load(dataset)


def test_wrong_shared_taxi_unit_is_rejected(dataset: Path) -> None:
    def edit(records: list[dict[str, object]]) -> None:
        next(r for r in records if r["price_id"].startswith("taxi_"))["basis"] = "per_person"

    edit_records(dataset, "prices.json", edit)
    with pytest.raises(DatasetValidationError, match="transport price unit"):
        JsonCatalog.load(dataset)


def test_wrong_room_occupancy_is_rejected(dataset: Path) -> None:
    edit_records(dataset, "accommodation.json", lambda r: r[0].update(max_guests_per_room=3))
    with pytest.raises(DatasetValidationError, match="occupancy mismatch"):
        JsonCatalog.load(dataset)


def test_invalid_coordinate_and_price_range_are_rejected(dataset: Path) -> None:
    edit_records(
        dataset, "places.json", lambda r: r[0].update(coordinates={"latitude": 91, "longitude": 55})
    )
    with pytest.raises(DatasetValidationError, match="latitude"):
        JsonCatalog.load(dataset)


def test_prepaid_card_credit_must_reconcile(dataset: Path) -> None:
    edit_records(dataset, "transport_fares.json", lambda r: r[0].update(included_credit_aed="24"))
    with pytest.raises(DatasetValidationError, match="cash/credit"):
        JsonCatalog.load(dataset)


def test_source_lineage_must_resolve(dataset: Path) -> None:
    def edit(records: list[dict[str, object]]) -> None:
        records[0]["evidence"]["source_ids"] = ["missing_source"]

    edit_records(dataset, "places.json", edit)
    with pytest.raises(DatasetValidationError, match="missing_source"):
        JsonCatalog.load(dataset)


def test_manifest_cannot_traverse_paths(dataset: Path) -> None:
    manifest_file = dataset / "manifest.json"
    manifest = json.loads(manifest_file.read_text())
    manifest["files"][0]["name"] = "../outside.json"
    manifest_file.write_text(json.dumps(manifest))
    with pytest.raises(DatasetValidationError, match="canonical data file"):
        JsonCatalog.load(dataset)


def test_record_versions_cannot_mix(dataset: Path) -> None:
    file = dataset / "places.json"
    payload = json.loads(file.read_text())
    payload["dataset_version"] = "other-version"
    file.write_text(json.dumps(payload))
    edit_records(dataset, "places.json", lambda r: None)
    with pytest.raises(DatasetValidationError, match="version mismatch"):
        JsonCatalog.load(dataset)
