from unittest.mock import Mock

import pandas as pd

import baseline_model
from physics import SENSORS
from prepare_rul import add_rul


def test_rul_is_calculated_per_engine_and_clipped_without_mutating_input():
    readings = pd.DataFrame({"unit": [2, 1, 1, 2], "cycle": [1, 3, 1, 4]})

    result = add_rul(readings, clip=2)

    assert result["rul"].tolist() == [3, 0, 2, 0]
    assert result["rul_clipped"].tolist() == [2, 0, 2, 0]
    assert readings.columns.tolist() == ["unit", "cycle"]


def test_prepare_data_parses_fd001_and_keeps_only_model_sensors(tmp_path):
    dataset = tmp_path / "train_FD001.txt"
    sensors = " ".join(str(number) for number in range(1, 22))
    dataset.write_text(f"81   1  0 0 0 {sensors}   \n81  5  0 0 0 {sensors}\n")

    prepared = baseline_model.get_prepared_data(dataset, max_clip=3)

    assert prepared.columns.tolist() == ["unit", "cycle", *SENSORS, "rul_clipped"]
    assert prepared["cycle"].tolist() == [1, 5]
    assert prepared["s21"].tolist() == [21, 21]
    assert prepared["rul_clipped"].tolist() == [3, 0]


def test_learning_keeps_engine_splits_separate_and_saves_model(monkeypatch, tmp_path):
    data = pd.DataFrame({"unit": [1, 66, 67, 80, 81, 100], "cycle": [1] * 6,
                         "s2": [10, 20, 30, 40, 50, 60], "rul_clipped": [6, 5, 4, 3, 2, 1]})
    model = Mock()
    model.predict.return_value = [4, 3]
    monkeypatch.setattr(baseline_model.xgb, "XGBRegressor", Mock(return_value=model))
    model_path = tmp_path / "model.json"
    monkeypatch.setattr(baseline_model, "MODEL_PATH", model_path)

    assert baseline_model.learning(data) is model

    (train, target), arguments = model.fit.call_args
    (validation, validation_target), = arguments["eval_set"]
    assert train.to_dict("list") == {"s2": [10, 20]}
    assert target.tolist() == [6, 5]
    assert validation.to_dict("list") == {"s2": [30, 40]}
    assert validation_target.tolist() == [4, 3]
    model.save_model.assert_called_once_with(model_path)
