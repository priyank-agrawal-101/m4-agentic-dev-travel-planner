"""Readiness rejects a read-only volume even when stored runs remain readable."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from dubai_planner.api.app import create_app
from dubai_planner.config import Settings


def test_readiness_requires_writable_persistent_storage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(
        dataset_path=Path(__file__).resolve().parents[1] / "data/curated",
        backend_database_path=tmp_path / "planner.sqlite3",
        backend_service_token=SecretStr("b" * 32),
        session_signing_secret=SecretStr("s" * 32),
    )
    with TestClient(create_app(settings, start_worker=False)) as client:
        assert client.get("/health").status_code == 200

        @contextmanager
        def readonly() -> Iterator[sqlite3.Connection]:
            conn = sqlite3.connect(f"file:{settings.backend_database_path}?mode=ro", uri=True)
            try:
                yield conn
            finally:
                conn.close()

        store = client.app.state.backend.store
        monkeypatch.setattr(store, "connect", readonly)
        # A read alone still succeeds, so this checks the hosting failure mode.
        with store.connect() as conn:
            conn.execute("SELECT 1 FROM runs LIMIT 1")
        response = client.get("/health")
        assert response.status_code == 503
        assert response.json()["status"] == "unavailable"
