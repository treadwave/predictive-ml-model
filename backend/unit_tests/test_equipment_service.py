import os
from unittest.mock import Mock

import pytest
from sqlalchemy import Connection


@pytest.fixture
def service(monkeypatch):
    # SQLAlchemy creates its engine on import. The tests supply a fake connection.
    monkeypatch.setenv("DATABASE_URL", os.getenv("TEST_DATABASE_URL", "postgresql+psycopg://localhost:1/unit"))
    monkeypatch.setenv("RUL_WARNING", "75")
    monkeypatch.setenv("RUL_CRITICAL", "30")
    monkeypatch.setenv("RUL_CLIP", "125")
    from app.services import equipment_service

    return equipment_service


@pytest.mark.parametrize(("rul", "status"), [(30, "critical"), (30.1, "warning"), (75, "warning"), (75.1, "normal")])
def test_rul_status_boundaries(service, rul, status):
    assert service.status_from_rul(rul) == status


def test_status_defaults_before_first_prediction(service):
    db = Mock(spec=Connection)
    db.execute.return_value.mappings.return_value = [{"id": 7, "predicted_rul": None}]

    assert service.get_status(db, 7) == {
        "equipment_id": 7,
        "status": "normal",
        "current_cycle": 0,
        "predicted_rul": 125.0,
        "defect_probability": 0.0,
        "residual": 0.0,
    }


def test_forecast_reaches_failure_cycle_and_clamps_lower_bound(service):
    db = Mock(spec=Connection)
    db.execute.return_value.mappings.return_value = [{"id": 7, "current_cycle": 10, "predicted_rul": 2.5}]

    forecast = service.get_forecast(db, 7)

    assert forecast["predicted_failure_cycle"] == 12
    assert [point["rul"] for point in forecast["points"]] == [2.5, 1.5, 0.5]
    assert [point["cycle"] for point in forecast["points"]] == [10, 11, 12]
    assert forecast["points"][-1]["rul_low"] == 0
