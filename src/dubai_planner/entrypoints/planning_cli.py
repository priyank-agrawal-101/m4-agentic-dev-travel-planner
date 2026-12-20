"""Structured-input planning and export CLI; no model or graph initialization."""

import json
import sys
from pathlib import Path

from pydantic import ValidationError

from dubai_planner.bootstrap import build_planning_service, load_settings
from dubai_planner.domain.common import PlanningStatus
from dubai_planner.domain.errors import PlannerError
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.services.exports import export_json, export_markdown
from dubai_planner.services.requirements import PlanningOptions


def run_plan(
    requirements_file: Path, options_file: Path | None, format_name: str, output_file: Path | None
) -> int:
    try:
        requirements = TravelRequirements.model_validate_json(requirements_file.read_text())
        options = (
            PlanningOptions.model_validate_json(options_file.read_text()) if options_file else None
        )
        result = build_planning_service(load_settings()).plan(requirements, options=options)
        rendered = export_markdown(result) if format_name == "markdown" else export_json(result)
        if output_file:
            output_file.write_text(rendered)
        else:
            print(rendered, end="")
        return 0 if result.status == PlanningStatus.COMPLETED else 2
    except ValidationError as error:
        print(
            json.dumps(
                {
                    "status": "error",
                    "code": "invalid_input",
                    "errors": error.errors(include_input=False, include_context=False),
                }
            ),
            file=sys.stderr,
        )
    except PlannerError as error:
        print(
            json.dumps({"status": "error", "code": error.code, "message": str(error)}),
            file=sys.stderr,
        )
    except OSError:
        print(
            json.dumps(
                {
                    "status": "error",
                    "code": "file_error",
                    "message": "Cannot read requirements/options or write the requested export",
                }
            ),
            file=sys.stderr,
        )
    return 1
