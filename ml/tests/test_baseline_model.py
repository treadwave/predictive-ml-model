import pandas as pd
from baseline_model import get_learning_data, get_prepared_data, get_validation_data

FEATURES = ["s2", "s3", "s4", "s7", "s8", "s9", "s11", "s12", "s13", "s14", "s15", "s17", "s20", "s21"]


def test_prepared_data_keeps_14_sensors_and_target(cmapss_file):
    df = get_prepared_data(cmapss_file({1: 4, 2: 3}), max_clip=2)
    assert list(df.columns) == ["unit", "cycle"] + FEATURES + ["rul_clipped"]
    assert df["rul_clipped"].tolist() == [2, 2, 1, 0, 2, 1, 0]


def test_train_and_validation_units_do_not_overlap():
    df = pd.DataFrame({"unit": range(1, 101)})
    learning = get_learning_data(df)["unit"]
    validation = get_validation_data(df)["unit"]
    assert learning.tolist() == list(range(1, 67))
    assert validation.tolist() == list(range(67, 81))
    assert set(learning).isdisjoint(validation)


def test_simulator_units_are_not_used_for_training():
    df = pd.DataFrame({"unit": range(1, 101)})
    used = set(get_learning_data(df)["unit"]) | set(get_validation_data(df)["unit"])
    assert used.isdisjoint(range(81, 101))
