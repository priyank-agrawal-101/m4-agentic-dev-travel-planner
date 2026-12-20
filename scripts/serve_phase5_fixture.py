"""Isolated fake backend for repeatable Phase 5 browser checks."""

from pathlib import Path

import uvicorn
from fastapi import FastAPI
from pydantic import SecretStr

from dubai_planner.adapters.json_catalog import CatalogSnapshot
from dubai_planner.agents.state import CandidateSelection, ParsedRequirements
from dubai_planner.agents.workflow import AgentWorkflow
from dubai_planner.api.app import create_app
from dubai_planner.config import ExecutionMode, Settings
from dubai_planner.domain.ports import ResponseT
from dubai_planner.jobs.worker import BackendFixtureClient
from dubai_planner.services.planning import PlanningService


class BrowserFixtureClient(BackendFixtureClient):
    def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
        if response_model is ParsedRequirements and "Preference clarification fixture" in prompt:
            return response_model.model_validate({"destination": "Dubai", "interests": ["culture"]})
        if response_model is CandidateSelection and '"BUDGET_EXCEEDED"' in prompt:
            return response_model.model_validate(
                {
                    "candidate_ids": tuple(
                        key
                        for key in self.snapshot.places
                        if key not in ("mosque", "etihad", "shindagha")
                    ),
                    "economical": True,
                    "summary": "Fixture: supported lower-cost alternatives",
                }
            )
        return super().generate(prompt, response_model)


def workflow(snapshot: CatalogSnapshot) -> AgentWorkflow:
    return AgentWorkflow(PlanningService(snapshot), BrowserFixtureClient(snapshot))


def app_factory() -> FastAPI:
    root = Path(__file__).resolve().parents[1]
    settings = Settings(
        _env_file=None,
        execution_mode=ExecutionMode.FIXTURE,
        dataset_path=root / "data/curated",
        backend_database_path=root / "data/runtime/phase-5-browser/planner.sqlite3",
        backend_service_token=SecretStr("b" * 32),
        session_signing_secret=SecretStr("s" * 32),
        allowed_frontend_origins=("http://localhost:3055",),
        max_daily_runs_per_session=100,
    )
    return create_app(settings, workflow_factory=workflow)


if __name__ == "__main__":
    uvicorn.run(app_factory(), host="127.0.0.1", port=8015)
