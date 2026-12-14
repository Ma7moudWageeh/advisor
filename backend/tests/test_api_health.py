"""AdVisor Backend — Health & Telemetry Endpoint Tests.

Verifies:
- GET /api/v1/health returns 200 OK with connected database.
- GET /api/v1/model-info returns 200 OK with version, schema hash, and 504 grid size.
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from ml_engine.constants import GRID_TOTAL_CANDIDATES


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient):
    """GET /api/v1/health returns operational status."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert isinstance(data["llm_ready"], bool)
    assert "timestamp" in data


def test_model_info_endpoint(client: TestClient):
    """GET /api/v1/model-info exposes registered model metadata."""
    response = client.get("/api/v1/model-info")
    assert response.status_code == 200
    data = response.json()
    assert "model_version" in data
    assert "feature_schema_hash" in data
    assert data["candidate_grid_size"] == GRID_TOTAL_CANDIDATES
    assert data["candidate_grid_size"] == 504
    assert "data_provenance" in data
    assert "evaluation_metrics" in data
