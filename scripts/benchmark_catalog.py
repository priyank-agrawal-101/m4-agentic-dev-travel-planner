"""Measure cold catalog loading and warm indexed reads on this machine."""

import json
from pathlib import Path
from statistics import median
from timeit import repeat

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.domain.common import Interest, TransportMode


def main() -> None:
    path = Path(__file__).resolve().parents[1] / "data/curated"
    snapshot = JsonCatalog.load(path)
    iterations = 10_000

    def reads() -> None:
        snapshot.get_place("al_fahidi")
        snapshot.get_price("entry_al_fahidi")
        snapshot.estimate("al_fahidi", "al_seef", TransportMode.WALKING)
        snapshot.search_places((Interest.CULTURE,), limit=5)
        snapshot.places_in_area("downtown")

    cold_ms = median(repeat(lambda: JsonCatalog.load(path), number=1, repeat=10)) * 1000
    warm_us = median(repeat(reads, number=iterations, repeat=5)) / iterations * 1_000_000
    print(
        json.dumps(
            {
                "dataset_version": snapshot.dataset_version,
                "cold_load_median_ms": round(cold_ms, 3),
                "warm_five_read_batch_median_us": round(warm_us, 3),
                "iterations_per_repeat": iterations,
                "warm_file_reads": 0,
                "note": "Local microbenchmark; excludes model, HTTP, and planning latency",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
