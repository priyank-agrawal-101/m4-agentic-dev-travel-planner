"""Export the implemented FastAPI contract; --check detects checked-in schema drift."""

import argparse
import json
from pathlib import Path

from dubai_planner.api.openapi import build_openapi_contract


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "contracts/openapi.json",
    )
    args = parser.parse_args()
    output: Path = args.output
    rendered = json.dumps(build_openapi_contract(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not output.exists() or output.read_text(encoding="utf-8") != rendered:
            print("Contract drift detected. Run python scripts/export_contracts.py.")
            return 1
        print("API contract is current.")
        return 0
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(rendered, encoding="utf-8")
    print(f"Generated {output.name} from FastAPI handlers (server not started).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
