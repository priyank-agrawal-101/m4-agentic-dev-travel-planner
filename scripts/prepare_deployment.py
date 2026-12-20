"""Prepare private manual hosting files without contacting Railway or Vercel."""

import argparse
import json
import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values
from pydantic import ValidationError

from dubai_planner.api.security import validate_backend_secrets
from dubai_planner.bootstrap import load_settings
from dubai_planner.config import Settings
from dubai_planner.domain.errors import ConfigurationError

ROOT = Path(__file__).resolve().parents[1]
HOSTING = ROOT / "data/runtime/phase-6-hosting"
SECRET_KEYS = ("BACKEND_SERVICE_TOKEN", "SESSION_SIGNING_SECRET")
PLACEHOLDER_FRONTEND = "https://REPLACE-FRONTEND-ORIGIN.example"
PLACEHOLDER_BACKEND = "https://REPLACE-BACKEND-ORIGIN.example"


def exact_origin(value: str) -> str:
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.path not in ("", "/")
        or url.query
        or url.fragment
        or any(char.isspace() for char in value)
    ):
        raise ValueError("Use an exact HTTPS origin without a path, query or credentials")
    return value.rstrip("/")


def private_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(descriptor, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(content)


def read_env(path: Path) -> dict[str, str]:
    return {key: value or "" for key, value in dotenv_values(path, interpolate=False).items()}


def write_env(path: Path, values: dict[str, str]) -> None:
    # Single-quoted dotenv values preserve JSON arrays, dollar signs and provider tokens.
    # Reject quotes/newlines instead of producing an ambiguous manual-import file.
    if any("'" in value or "\n" in value or "\r" in value for value in values.values()):
        raise ValueError("An environment value cannot be represented in the manual import format")
    private_write(
        path,
        "# Private: import only into the named hosting environment.\n"
        + "".join(f"{key}='{value}'\n" for key, value in values.items()),
    )


def matching_secrets(environment: str) -> dict[str, str]:
    path = HOSTING / f"{environment}-secrets.json"
    if path.exists():
        data = json.loads(path.read_text())
        if not isinstance(data, dict) or any(
            not isinstance(data.get(key), str) or len(data[key]) < 32 for key in SECRET_KEYS
        ):
            raise ValueError("Existing hosting secret file is invalid; do not replace it blindly")
        return {key: data[key] for key in SECRET_KEYS}
    data = {key: secrets.token_urlsafe(48) for key in SECRET_KEYS}
    private_write(path, json.dumps(data, indent=2) + "\n")
    return data


def check_bundle(directory: Path) -> dict[str, object]:
    backend, frontend = read_env(directory / "backend.env"), read_env(directory / "frontend.env")
    pending = [
        key
        for key, value in {
            "APP_ORIGIN": frontend.get("APP_ORIGIN", ""),
            "BACKEND_URL": frontend.get("BACKEND_URL", ""),
            "LLM_API_KEY": backend.get("LLM_API_KEY", ""),
            "REVIEW_LLM_API_KEY": backend.get("REVIEW_LLM_API_KEY", ""),
        }.items()
        if not value or "REPLACE-" in value
    ]
    checks = {
        "matching_service_and_session_secrets": all(
            backend.get(key) == frontend.get(key) and len(backend.get(key, "")) >= 32
            for key in SECRET_KEYS
        ),
        "frontend_server_only_fields": set(frontend) == {"BACKEND_URL", "APP_ORIGIN", *SECRET_KEYS},
        "persistent_database_path": backend.get("BACKEND_DATABASE_PATH") == "/data/planner.sqlite3",
        "single_worker": backend.get("JOB_CONCURRENCY") == "1",
        "optional_data_disabled": all(
            backend.get(key) == "false"
            for key in ("ENABLE_EXTERNAL_PLACE_ENRICHMENT", "ENABLE_WEATHER")
        ),
        "explicit_independent_reviewer": all(
            backend.get(key)
            for key in ("REVIEW_LLM_PROVIDER", "REVIEW_LLM_MODEL", "REVIEW_LLM_API_KEY")
        ),
    }
    origin = exact_origin(frontend.get("APP_ORIGIN", ""))
    exact_origin(frontend.get("BACKEND_URL", ""))
    checks["exact_origin_allowlist"] = json.loads(backend["ALLOWED_FRONTEND_ORIGINS"]) == [origin]
    values: dict[str, object] = {
        key.lower(): value or None
        for key, value in backend.items()
        if key.lower() in Settings.model_fields
    }
    values["allowed_frontend_origins"] = (origin,)
    if not pending:
        settings = Settings.model_validate(values)
        validate_backend_secrets(settings)
        checks["typed_backend_settings"] = True
    ready = not pending and all(checks.values())
    return {
        "status": "ready_for_manual_deployment" if ready else "configuration_pending",
        "ready": ready,
        "pending_fields": pending,
        "checks": checks,
        "remote_changes": False,
        "hosted_verified": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", choices=("production", "preview"), default="production")
    parser.add_argument("--frontend-origin", type=exact_origin)
    parser.add_argument("--backend-url", type=exact_origin)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument(
        "--check", action="store_true", help="Validate existing files without rewriting"
    )
    args = parser.parse_args()
    directory = args.output_dir or HOSTING / "manual" / args.environment
    try:
        if args.check:
            if any(not (directory / name).is_file() for name in ("backend.env", "frontend.env")):
                parser.error("Generate the deployment pack first")
            report = check_bundle(directory)
            print(json.dumps(report, indent=2))
            return 0 if report["ready"] else 1
        settings = load_settings(ROOT)
        shared = matching_secrets(args.environment)
        frontend_origin = args.frontend_origin or PLACEHOLDER_FRONTEND
        backend_url = args.backend_url or PLACEHOLDER_BACKEND
        backend = read_env(ROOT / "deploy/backend.env.example")
        backend.update(shared)
        backend.update(
            {
                "ALLOWED_FRONTEND_ORIGINS": json.dumps([frontend_origin]),
                "LLM_PROVIDER": settings.llm_provider or backend["LLM_PROVIDER"],
                "LLM_MODEL": settings.llm_model or backend["LLM_MODEL"],
                "LLM_API_KEY": settings.llm_api_key.get_secret_value()
                if settings.llm_api_key
                else "",
                "REVIEW_LLM_PROVIDER": settings.llm_provider or backend["REVIEW_LLM_PROVIDER"],
                "REVIEW_LLM_MODEL": settings.llm_model or backend["REVIEW_LLM_MODEL"],
                "REVIEW_LLM_API_KEY": settings.llm_api_key.get_secret_value()
                if settings.llm_api_key
                else "",
            }
        )
        frontend = {"BACKEND_URL": backend_url, "APP_ORIGIN": frontend_origin, **shared}
        write_env(directory / "backend.env", backend)
        write_env(directory / "frontend.env", frontend)
        record_path = directory / "release-record.json"
        if not record_path.exists():
            record = json.loads((ROOT / "deploy/release-record.example.json").read_text())
            record["environment"] = args.environment
            private_write(record_path, json.dumps(record, indent=2) + "\n")
        report = check_bundle(directory)
        private_write(directory / "configuration-check.json", json.dumps(report, indent=2) + "\n")
        private_write(
            directory / "README.md",
            (
                f"# Private {args.environment} deployment pack\n\n"
                "Import backend.env into the matching Railway service and frontend.env into the "
                "matching Vercel environment. The frontend file contains no model credentials.\n\n"
                "Replace URL placeholders or regenerate with --frontend-origin and --backend-url. "
                "Regeneration preserves shared secrets and the existing release record, "
                "but rewrites "
                "the two generated environment files. Keep these files private.\n\n"
                "Follow deploy/MANUAL-DEPLOYMENT.md, then fill release-record.json with actual "
                "deployment IDs, URLs and verification evidence. "
                "No remote deployment was performed.\n"
            ),
        )
        print(json.dumps({"directory": str(directory), **report}, indent=2))
        return 0
    except (ConfigurationError, ValidationError, ValueError, OSError, KeyError):
        parser.error("Cannot prepare/validate hosting files; check templates and private settings")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
