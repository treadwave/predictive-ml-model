import pandas as pd
import pytest
from prepare_rul import COLUMNS, SENSOR_COLS, add_rul, analyze_sensors, load_train


def test_load_train_drops_trailing_empty_columns(cmapss_file):
    df = load_train(cmapss_file({1: 3, 2: 2}))
    assert list(df.columns) == COLUMNS
    assert len(df) == 5
    assert df.isna().sum().sum() == 0


def test_rul_counts_down_to_zero_per_unit():
    df = pd.DataFrame({"unit": [1, 1, 1, 2, 2], "cycle": [1, 2, 3, 1, 2]})
    assert add_rul(df)["rul"].tolist() == [2, 1, 0, 1, 0]


def test_rul_clip_is_piecewise_linear():
    df = pd.DataFrame({"unit": [1] * 5, "cycle": [1, 2, 3, 4, 5]})
    result = add_rul(df, clip=2)
    assert result["rul"].tolist() == [4, 3, 2, 1, 0]
    assert result["rul_clipped"].tolist() == [2, 2, 2, 1, 0]


def test_no_clip_means_no_clipped_column():
    df = pd.DataFrame({"unit": [1, 1], "cycle": [1, 2]})
    assert "rul_clipped" not in add_rul(df).columns


def test_add_rul_does_not_change_input_or_leave_helper_column():
    df = pd.DataFrame({"unit": [1, 1], "cycle": [1, 2]})
    result = add_rul(df, clip=125)
    assert list(df.columns) == ["unit", "cycle"]
    assert "max_cycle" not in result.columns


def test_analyze_sensors_flags_constant_and_correlated():
    df = pd.DataFrame({"rul": [4, 3, 2, 1, 0]})
    for column in SENSOR_COLS:
        df[column] = [1.0] * 5
    df["s2"] = [1.0, 2.0, 3.0, 4.0, 5.0]
    with pytest.warns(RuntimeWarning):
        report = analyze_sensors(df).set_index("датчик")
    assert len(report) == 21
    assert bool(report.loc["s1", "константа"]) is True
    assert bool(report.loc["s2", "константа"]) is False
    assert report.loc["s2", "spearman_с_RUL"] == pytest.approx(-1.0)
