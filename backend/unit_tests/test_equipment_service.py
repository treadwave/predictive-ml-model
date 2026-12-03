from datetime import date
from types import SimpleNamespace

import pytest
from fakes import FakeDB

from app.services import equipment_service, predict_service
from app.services.equipment_service import SENSOR_CODES, status_from_rul


def prediction_row(**overrides):
    row = {"id": 1, "name": "Turbofan №81", "type": "turbofan", "unit_number": 81,
           "last_maintenance_date": date(2026, 2, 3), "current_cycle": 100, "predicted_rul": 50.0,
           "defect_probability": 0.2, "residual": 0.05}
    row.update(overrides)
    return row


@pytest.fixture
def latest(monkeypatch):
    items = []
    monkeypatch.setattr(equipment_service, "_latest_predictions", lambda db, equipment_id=None: items)
    return items


@pytest.mark.parametrize("rul, status", [
    (0, "critical"), (30, "critical"), (30.5, "warning"), (31, "warning"),
    (75, "warning"), (75.1, "normal"), (125, "normal"),
])
def test_status_thresholds(rul, status):
    assert status_from_rul(rul) == status


def test_latest_predictions_adds_status():
    db = FakeDB([prediction_row(predicted_rul=20.0)])
    assert equipment_service._latest_predictions(db)[0]["status"] == "critical"


def test_equipment_without_prediction_gets_defaults():
    db = FakeDB([prediction_row(current_cycle=None, predicted_rul=None, defect_probability=None, residual=None)])
    item = equipment_service._latest_predictions(db)[0]
    assert item["current_cycle"] == 0
    assert item["predicted_rul"] == 125.0
    assert item["defect_probability"] == 0.0
    assert item["residual"] == 0.0
    assert item["status"] == "normal"


def test_list_equipment_returns_public_fields_only():
    db = FakeDB([prediction_row(id=1), prediction_row(id=2, predicted_rul=10.0)])
    items = equipment_service.list_equipment(db)
    assert [item["id"] for item in items] == [1, 2]
    assert set(items[0]) == {"id", "name", "type", "unit_number", "last_maintenance_date",
                             "current_cycle", "status", "predicted_rul"}
    assert items[1]["status"] == "critical"


def test_get_equipment_missing_returns_none():
    assert equipment_service.get_equipment(FakeDB([]), 999) is None


def test_get_status_maps_fields(latest):
    latest.append({**prediction_row(id=5), "status": "warning"})
    assert equipment_service.get_status(None, 5) == {
        "equipment_id": 5, "status": "warning", "current_cycle": 100, "predicted_rul": 50.0,
        "defect_probability": 0.2, "residual": 0.05,
    }


def test_get_status_missing_returns_none(latest):
    assert equipment_service.get_status(None, 5) is None


def test_predict_service_returns_status(latest):
    latest.append({**prediction_row(id=3), "status": "warning"})
    assert predict_service.run_prediction(None, 3)["equipment_id"] == 3


def test_forecast_goes_from_current_cycle_to_failure(latest):
    latest.append({**prediction_row(id=7, current_cycle=100, predicted_rul=10.0), "status": "critical"})
    forecast = equipment_service.get_forecast(None, 7)
    assert forecast["predicted_failure_cycle"] == 110
    assert len(forecast["points"]) == 11
    assert forecast["points"][0] == {"cycle": 100, "rul": 10.0, "rul_low": 8.0, "rul_high": 12.0}
    assert forecast["points"][-1] == {"cycle": 110, "rul": 0.0, "rul_low": 0.0, "rul_high": 3.2}


def test_forecast_interval_widens_and_never_goes_below_zero(latest):
    latest.append({**prediction_row(current_cycle=0, predicted_rul=40.0), "status": "warning"})
    points = equipment_service.get_forecast(None, 1)["points"]
    widths = [p["rul_high"] - p["rul"] for p in points]
    assert widths == sorted(widths)
    assert all(p["rul_low"] >= 0 for p in points)
    assert all(p["rul_low"] <= p["rul"] <= p["rul_high"] for p in points)


def test_forecast_fractional_rul_rounds_horizon_down(latest):
    latest.append({**prediction_row(current_cycle=10, predicted_rul=2.7), "status": "critical"})
    forecast = equipment_service.get_forecast(None, 1)
    assert forecast["predicted_failure_cycle"] == 12
    assert [p["rul"] for p in forecast["points"]] == [2.7, 1.7, 0.7]


def test_forecast_missing_returns_none(latest):
    assert equipment_service.get_forecast(None, 1) is None


def test_history_unknown_equipment_returns_none(monkeypatch):
    monkeypatch.setattr(equipment_service, "equipment_exists", lambda db, equipment_id: False)
    assert equipment_service.get_history(FakeDB(), 1, None, None, 10) is None


def test_history_is_ascending_and_skips_empty_sensors(monkeypatch):
    monkeypatch.setattr(equipment_service, "equipment_exists", lambda db, equipment_id: True)
    newest = {"cycle": 2, **{code: 1.0 for code in SENSOR_CODES}}
    oldest = {"cycle": 1, **{code: 0.5 for code in SENSOR_CODES}, "s21": None}
    history = equipment_service.get_history(FakeDB([newest, oldest]), 1, None, None, 10)
    assert [row["cycle"] for row in history] == [1, 2]
    assert "s21" not in history[0]["sensors"]
    assert len(history[1]["sensors"]) == 14


def test_physics_unknown_equipment_returns_none(monkeypatch):
    monkeypatch.setattr(equipment_service, "equipment_exists", lambda db, equipment_id: False)
    assert equipment_service.get_physics(FakeDB(), 1, 10) is None


def test_physics_actual_is_expected_plus_residual(monkeypatch):
    monkeypatch.setattr(equipment_service, "equipment_exists", lambda db, equipment_id: True)
    rows = [SimpleNamespace(cycle=2, predicted_degradation=0.2, residual=0.05),
            SimpleNamespace(cycle=1, predicted_degradation=0.1, residual=-0.02)]
    points = equipment_service.get_physics(FakeDB(rows), 1, 10)
    assert [p["cycle"] for p in points] == [1, 2]
    assert points[0]["actual"] == pytest.approx(0.08)
    assert points[1] == {"cycle": 2, "expected": 0.2, "actual": pytest.approx(0.25), "residual": 0.05}
