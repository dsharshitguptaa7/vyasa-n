"""
Unit & Contract Test Suite for Public Grievance Transparency Statistics API
Tests endpoint GET /api/modules/atharva-veda/nivaran/public/stats
Hermetic, database-free, zero-network test suite.
"""

from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_db
from app.modules.atharva_veda.nivaran.services.grievance_service import GrievanceService


@pytest.fixture
def mock_db():
    session = MagicMock()
    return session


@pytest.fixture
def client():
    c = TestClient(app)
    yield c
    app.dependency_overrides.clear()


def test_public_grievance_stats_endpoint(client, mock_db):
    """
    Verify public stats endpoint returns live aggregated metrics without PII.
    """
    app.dependency_overrides[get_db] = lambda: mock_db
    mock_stats = {
        "registered_applicants": 775,
        "grievances_resolved": 48,
    }

    with patch.object(GrievanceService, "get_public_transparency_stats", return_value=mock_stats) as mock_service:
        response = client.get("/api/modules/atharva-veda/nivaran/public/stats")
        assert response.status_code == 200

        payload = response.json()
        assert payload["success"] is True
        assert "data" in payload
        data = payload["data"]

        # Verify expected fields and values
        assert data["registered_applicants"] == 775
        assert data["grievances_resolved"] == 48

        # Verify zero PII is returned
        pii_keywords = ["email", "name", "phone", "password", "applicant_id", "user_id", "title", "description"]
        for key in data.keys():
            for pii in pii_keywords:
                assert pii not in key.lower()

        assert mock_service.call_count == 1


def test_grievance_service_transparency_stats_query_structure(mock_db):
    """
    Verify GrievanceService.get_public_transparency_stats executes scalar queries correctly.
    """
    mock_db.scalar.side_effect = [120, 35]

    stats = GrievanceService.get_public_transparency_stats(mock_db)

    assert stats == {
        "registered_applicants": 120,
        "grievances_resolved": 35,
    }
    assert mock_db.scalar.call_count == 2


def test_public_grievance_stats_zero_handling(client, mock_db):
    """
    Verify that if service returns zero counts, the API correctly responds with zero counts.
    """
    app.dependency_overrides[get_db] = lambda: mock_db
    mock_stats = {
        "registered_applicants": 0,
        "grievances_resolved": 0,
    }

    with patch.object(GrievanceService, "get_public_transparency_stats", return_value=mock_stats):
        response = client.get("/api/modules/atharva-veda/nivaran/public/stats")
        assert response.status_code == 200

        data = response.json()["data"]
        assert data["registered_applicants"] == 0
        assert data["grievances_resolved"] == 0
