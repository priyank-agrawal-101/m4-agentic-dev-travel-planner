"""Validate reviewed canonical files before atomically publishing their manifest."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.data.schemas import DATA_FILES


def publish(path: Path) -> None:
    manifest_path = path / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    files = []
    for name in DATA_FILES:
        content = (path / name).read_bytes()
        envelope = json.loads(content)
        files.append(
            {
                "name": name,
                "record_count": len(envelope["records"]),
                "sha256": sha256(content).hexdigest(),
            }
        )
    manifest["files"] = files
    # Stage all files in an isolated directory: a failed validation preserves publication.
    with TemporaryDirectory() as temporary:
        staged = Path(temporary)
        for name in DATA_FILES:
            (staged / name).write_bytes((path / name).read_bytes())
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        JsonCatalog.load(staged)
        with NamedTemporaryFile(dir=path, delete=False) as output:
            output.write((staged / "manifest.json").read_bytes())
            temporary_manifest = Path(output.name)
        temporary_manifest.replace(manifest_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset", type=Path, default=Path(__file__).resolve().parents[1] / "data/curated"
    )
    publish(parser.parse_args().dataset)
