"""Opt-in real-provider backend on isolated localhost ports and persistent test storage."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn

from dubai_planner.api.app import create_app
from dubai_planner.bootstrap import load_settings
from dubai_planner.config import ExecutionMode

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("original", "release"), required=True)
    parser.add_argument("--port", type=int, default=8026)
    parser.add_argument("--origin", default="http://localhost:3066")
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    origin = urlsplit(args.origin)
    if origin.scheme != "http" or origin.hostname not in ("localhost", "127.0.0.1"):
        parser.error("Use an owned localhost HTTP frontend origin")
    if origin.path or origin.query or origin.fragment or origin.username or origin.password:
        parser.error("Use an exact frontend origin")
    if not 1 <= args.port <= 65535:
        parser.error("Invalid backend port")
    settings = load_settings(ROOT)
    if not settings.llm_provider or not settings.llm_model or not settings.llm_api_key:
        parser.error("Configure the documented main provider fields first")
    updates: dict[str, object] = {
        "execution_mode": ExecutionMode.LIVE,
        "backend_database_path": args.directory.resolve() / "planner.sqlite3",
        "allowed_frontend_origins": (args.origin,),
        "enable_external_place_enrichment": False,
        "enable_weather": False,
    }
    if args.profile == "release":
        updates.update(
            {
                "review_llm_provider": settings.llm_provider,
                "review_llm_model": settings.llm_model,
                "review_llm_api_key": settings.llm_api_key,
                "reasoning_llm_provider": None,
                "reasoning_llm_model": None,
                "reasoning_llm_api_key": None,
            }
        )
    settings = settings.model_copy(update=updates)
    args.directory.mkdir(parents=True, exist_ok=True)
    (args.directory / "runtime-profile.json").write_text(
        json.dumps(
            {
                "profile": args.profile,
                "execution_mode": "live",
                "frontend_origin": args.origin,
                "main_provider": settings.llm_provider,
                "main_model": settings.llm_model,
                "review_provider": settings.review_llm_provider,
                "review_model": settings.review_llm_model,
                "reasoning_provider": settings.reasoning_llm_provider,
                "reasoning_model": settings.reasoning_llm_model,
                "max_calls_per_run": settings.max_model_calls_per_run,
                "max_revisions": settings.max_revisions,
                "active_deadline_seconds": settings.run_timeout_seconds,
                "optional_data_disabled": True,
            },
            indent=2,
        )
        + "\n"
    )
    uvicorn.run(create_app(settings), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
