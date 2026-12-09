from types import SimpleNamespace

import numpy as np
import pandas as pd
import physics
import pytest
from physics import SENSORS, PhysicsModel, Weather, acceleration, damage


@pytest.fixture
def model():
    direction = np.zeros(len(SENSORS))
    direction[0] = 1.0
    return PhysicsModel(mean=np.zeros(len(SENSORS)), std=np.ones(len(SENSORS)), direction=direction,
                        healthy=0.0, failed=1.0, a=0.5, b=0.01)


def readings(rows):
    data = []
    for equipment_id, cycle, value in rows:
        data.append({"equipment_id": equipment_id, "cycle": cycle, **{s: 0.0 for s in SENSORS}, SENSORS[0]: value})
    return pd.DataFrame(data)


def test_damage_starts_at_zero_and_grows():
    values = damage(np.array([0.0, 50.0, 100.0, 200.0]), 0.5, 0.01)
    assert values[0] == 0.0
    assert np.all(np.diff(values) > 0)


def test_no_weather_means_no_acceleration():
    assert acceleration(None) == 1.0


def test_standard_atmosphere_has_factor_one():
    assert acceleration(15.0) == pytest.approx(1.0)


@pytest.mark.parametrize("temperature, factor", [(-20.0, 0.63), (35.0, 1.24)])
def test_arrhenius_matches_documented_values(temperature, factor):
    assert acceleration(temperature) == pytest.approx(factor, abs=0.01)


def test_heat_accelerates_and_cold_slows_wear():
    assert acceleration(-10) < acceleration(0) < acceleration(15) < acceleration(30)


def test_observed_scales_healthy_to_zero_and_failed_to_one():
    direction = np.zeros(len(SENSORS))
    direction[0] = 1.0
    scaled = PhysicsModel(np.zeros(len(SENSORS)), np.ones(len(SENSORS)), direction,
                          healthy=2.0, failed=6.0, a=0.5, b=0.01)
    sensors = np.zeros((3, len(SENSORS)))
    sensors[:, 0] = [2.0, 4.0, 6.0]
    assert scaled.observed(sensors).tolist() == pytest.approx([0.0, 0.5, 1.0])


@pytest.mark.parametrize("tau", [1.0, 50.0, 180.0])
def test_age_is_inverse_of_expected(model, tau):
    assert model.age(model.expected(tau)) == pytest.approx(tau)


def test_predict_first_cycle_without_state(model):
    state = {}
    result = physics.predict(model, readings([(1, 10, 0.3)]), state, factor=1.0)
    expected = model.expected(10.0)
    assert result.loc[0, "predicted_degradation"] == pytest.approx(expected)
    assert result.loc[0, "residual"] == pytest.approx(0.3 - expected)
    assert state[1] == (10, pytest.approx(expected), pytest.approx(0.3))


def test_predict_factor_scales_equivalent_age(model):
    result = physics.predict(model, readings([(1, 10, 0.0)]), {}, factor=2.0)
    assert result.loc[0, "predicted_degradation"] == pytest.approx(model.expected(20.0))


def test_predict_smooths_actual_degradation(model):
    state = {1: (10, model.expected(10.0), 0.2)}
    result = physics.predict(model, readings([(1, 11, 1.2)]), state, factor=1.0, smoothing=0.5)
    assert state[1][2] == pytest.approx(0.7)
    assert result.loc[0, "predicted_degradation"] == pytest.approx(model.expected(11.0))


def test_batches_give_same_result_as_one_pass(model):
    rows = [(1, 1, 0.1), (1, 2, 0.15), (1, 3, 0.3), (2, 1, 0.0), (2, 2, 0.05)]
    whole = physics.predict(model, readings(rows), {}, factor=1.3)

    state = {}
    first = physics.predict(model, readings([rows[0], rows[3]]), state, factor=1.3)
    second = physics.predict(model, readings([rows[1], rows[2], rows[4]]), state, factor=1.3)
    parts = pd.concat([first, second]).sort_values(["equipment_id", "cycle"]).reset_index(drop=True)

    pd.testing.assert_frame_equal(whole, parts)


def test_equipment_are_independent(model):
    state = {}
    result = physics.predict(model, readings([(1, 5, 0.9), (2, 5, 0.1)]), state, factor=1.0)
    assert result["predicted_degradation"].nunique() == 1
    assert result.loc[0, "residual"] - result.loc[1, "residual"] == pytest.approx(0.8)


@pytest.fixture
def clock(monkeypatch):
    now = SimpleNamespace(value=0.0)
    monkeypatch.setattr(physics, "time", SimpleNamespace(monotonic=lambda: now.value))
    return now


def test_weather_is_cached_for_ttl(clock):
    calls = []
    weather = Weather(0, 0, fetch=lambda: calls.append(1) or 10.0, ttl=3600)
    assert weather.temperature() == 10.0
    clock.value = 3599
    assert weather.temperature() == 10.0
    assert len(calls) == 1
    clock.value = 3600
    weather.temperature()
    assert len(calls) == 2


def test_weather_without_cache_returns_none_on_error(clock):
    def fail():
        raise OSError("offline")

    assert Weather(0, 0, fetch=fail).temperature() is None


def test_weather_keeps_last_value_on_error_and_retries_later(clock):
    answers = [12.0]

    def fetch():
        if answers:
            return answers.pop()
        raise OSError("offline")

    weather = Weather(0, 0, fetch=fetch, ttl=10, retry=5)
    assert weather.temperature() == 12.0
    clock.value = 10
    assert weather.temperature() == 12.0
    answers.append(20.0)
    clock.value = 14
    assert weather.temperature() == 12.0
    clock.value = 15
    assert weather.temperature() == 20.0
