"""A local foundation smoke check with no live-provider calls."""

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path

from dubai_planner.bootstrap import build_fixture_context, load_settings
from dubai_planner.domain.errors import PlannerError
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.entrypoints.agent_cli import run_agent
from dubai_planner.entrypoints.planning_cli import run_plan


def _foundation() -> int:
    try:
        context = build_fixture_context(load_settings())
        requirements = context.model.generate(
            "Validate the scripted foundation request", TravelRequirements
        )
    except PlannerError as error:
        print(
            json.dumps({"status": "error", "code": error.code, "message": str(error)}),
            file=sys.stderr,
        )
        return 1
    print(
        json.dumps(
            {
                "status": "foundation_ready",
                "mode": "fixture",
                "fixture_model_calls": 1,
                "live_model_calls": 0,
                "planning_implemented": True,
                "planning_executed": False,
                "requirements": requirements.model_dump(mode="json"),
                "dependencies": {
                    name: version(name)
                    for name in ("pydantic", "pydantic-settings", "langgraph", "fastapi")
                },
            },
            indent=2,
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Dubai planner foundation check or structured planning"
    )
    commands = parser.add_subparsers(dest="command")
    plan = commands.add_parser("plan", help="Plan using validated JSON requirements; no LLM calls")
    plan.add_argument("--requirements", type=Path, required=True)
    plan.add_argument("--options", type=Path)
    plan.add_argument("--format", choices=("json", "markdown"), default="json")
    plan.add_argument("--output", type=Path)
    agent = commands.add_parser(
        "agent", help="Run the configured graph with natural-language input"
    )
    agent.add_argument("--live", action="store_true", required=True)
    agent.add_argument("--request", required=True)
    agent.add_argument("--inputs", type=Path)
    agent.add_argument("--answers", type=Path)
    agent.add_argument("--format", choices=("json", "markdown"), default="json")
    agent.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "plan":
        return run_plan(args.requirements, args.options, args.format, args.output)
    if args.command == "agent":
        return run_agent(args.request, args.inputs, args.answers, args.format, args.output)
    return _foundation()
