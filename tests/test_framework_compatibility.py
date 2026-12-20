from decimal import Decimal
from typing import TypedDict

from fastapi import FastAPI
from langgraph.graph import END, START, StateGraph

from dubai_planner.adapters.fakes import FakeStructuredModelClient
from dubai_planner.domain.requirements import TravelRequirements


def test_pinned_graph_supports_structured_fake_injection() -> None:
    class State(TypedDict):
        requirements: TravelRequirements

    client = FakeStructuredModelClient(({"duration_days": 1, "total_budget_aed": "50.10"},))

    def parse(state: State) -> State:
        return {"requirements": client.generate("Scripted integration check", TravelRequirements)}

    builder = StateGraph(State)
    builder.add_node("structured_check", parse)
    builder.add_edge(START, "structured_check")
    builder.add_edge("structured_check", END)
    graph = builder.compile()
    result = graph.invoke({})
    assert result["requirements"].total_budget_aed == Decimal("50.10")
    assert client.call_count == 1


def test_pinned_fastapi_builds_openapi_from_domain_models() -> None:
    app = FastAPI()

    @app.post("/schema-check", response_model=TravelRequirements)
    def validate_contract(requirements: TravelRequirements) -> TravelRequirements:
        return requirements

    schema = app.openapi()
    assert schema["openapi"] == "3.1.0"
    assert "/schema-check" in schema["paths"]
    assert any("TravelRequirements" in name for name in schema["components"]["schemas"])
