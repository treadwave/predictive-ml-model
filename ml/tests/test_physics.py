from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

import physics


@pytest.mark.parametrize(("temperature", "factor"), [(None, 1.0), (0, 0.83), (15, 1.0), (30, 1.18)])
def test_arrhenius_acceleration(temperature, factor):
    assert physics.acceleration(temperature) == pytest.approx(factor, abs=0.01)


def test_physics_prediction_continues_state_per_equipment_across_batches():
    count = len(physics.SENSORS)
    model = physics.PhysicsModel(
        mean=np.zeros(count), std=np.ones(count), direction=np.eye(count)[0],
        healthy=0, failed=1, a=0.5, b=0.01,
    )
    first_batch = pd.DataFrame(0.0, index=range(2), columns=physics.SENSORS)
    first_batch = first_batch.assign(equipment_id=[1, 2], cycle=[2, 2], s2=[0.2, 0.4])
    second_batch = first_batch.assign(cycle=[5, 3], s2=[0.6, 0.8])
    state = {}

    physics.predict(model, first_batch, state, factor=1)
    result = physics.predict(model, second_batch, state, factor=2, smoothing=0.25)

    assert result["equipment_id"].tolist() == [1, 2]
    expected = [model.expected(8), model.expected(4)]
    assert result["predicted_degradation"].tolist() == pytest.approx(expected)
    assert result["residual"].tolist() == pytest.approx([0.3 - expected[0], 0.5 - expected[1]])
    assert state[1] == pytest.approx((5, expected[0], 0.3))
    assert state[2] == pytest.approx((3, expected[1], 0.5))


def test_weather_uses_cached_value_until_ttl_and_during_outage(monkeypatch):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(physics, "time", SimpleNamespace(monotonic=lambda: clock.now))
    fetch = Mock(side_effect=[17.0, OSError("unavailable"), 20.0])
    weather = physics.Weather(55.75, 37.62, fetch=fetch)

    assert weather.temperature() == 17
    clock.now += 3599
    assert weather.temperature() == 17
    assert fetch.call_count == 1
    clock.now += 1
    assert weather.temperature() == 17
    assert fetch.call_count == 2
    clock.now += 299
    assert weather.temperature() == 17
    assert fetch.call_count == 2
    clock.now += 1
    assert weather.temperature() == 20
    assert fetch.call_count == 3


def test_weather_cold_start_outage_uses_neutral_factor():
    weather = physics.Weather(55.75, 37.62, fetch=Mock(side_effect=OSError("unavailable")))

    assert weather.temperature() is None
    assert physics.acceleration(weather.temperature()) == 1
