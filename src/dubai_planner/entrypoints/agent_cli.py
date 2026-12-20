"""Explicit live natural-language graph execution and same-process clarification."""

import json
import sys
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from dubai_planner.api.contracts import StartRunRequest, StructuredInputs
from dubai_planner.bootstrap import build_agent_workflow, load_settings
from dubai_planner.domain.errors import PlannerError
from dubai_planner.services.exports import export_json, export_markdown


def run_agent(
    text: str, inputs: Path | None, answers: Path | None, format_name: str, output: Path | None
) -> int:
    try:
        explicit = (
            StructuredInputs.model_validate_json(inputs.read_text())
            if inputs
            else StructuredInputs()
        )
        workflow = build_agent_workflow(load_settings())
        outcome = workflow.start(
            StartRunRequest(submission_id=uuid4(), request_text=text, structured_inputs=explicit)
        )
        if outcome.questions and answers:
            outcome = workflow.resume(outcome.run_id, json.loads(answers.read_text()))
        if outcome.result:
            content = (
                export_markdown(outcome.result)
                if format_name == "markdown"
                else export_json(outcome.result)
            )
            code = 0 if outcome.result.status == "completed" else 2
        else:
            content = (
                json.dumps(
                    {
                        "run_id": str(outcome.run_id),
                        "status": "clarification_required",
                        "questions": [q.model_dump(mode="json") for q in outcome.questions],
                    },
                    indent=2,
                )
                + "\n"
            )
            code = 2
        if output:
            output.write_text(content)
        else:
            print(content, end="")
        return code
    except PlannerError as error:
        print(json.dumps({"code": error.code, "message": str(error)}), file=sys.stderr)
    except (ValueError, OSError, ValidationError):
        print(
            json.dumps(
                {
                    "code": "invalid_input",
                    "message": "Check request, configuration and input/export files",
                }
            ),
            file=sys.stderr,
        )
    return 1
