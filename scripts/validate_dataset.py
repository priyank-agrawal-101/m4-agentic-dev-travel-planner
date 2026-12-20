"""Offline schema, checksum, lineage, reference, and seed-coverage validation."""

import argparse
import json
import sys
from pathlib import Path

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.domain.errors import DatasetValidationError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset", type=Path, default=Path(__file__).resolve().parents[1] / "data/curated"
    )
    try:
        snapshot = JsonCatalog.load(parser.parse_args().dataset)
    except DatasetValidationError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "status": "dataset_valid",
                "schema_version": snapshot.manifest.schema_version,
                "dataset_version": snapshot.dataset_version,
                "snapshot_id": snapshot.snapshot_id,
                "active_places": len(snapshot.places),
                "excluded_places": len(snapshot.excluded_places),
                "counts": {f.name: f.record_count for f in snapshot.manifest.files},
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
