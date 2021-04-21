import pandas as pd
import pytest

from python.iadb.hotel.smith_travel_research.census.data_types import BoolType, CategoricalType


def test_converting_boolean_data_type_converts_to_strings():
    bool_converter = BoolType(truthy=["Y"], falsey=["N"])

    series = pd.Series(["N", "Y"])

    converted = bool_converter.convert_column(series)

    expected = pd.Series([False, True])
    pd.testing.assert_series_equal(converted, expected)


def test_converting_boolean_data_type_raises_if_value_is_invalid():
    bool_converter = BoolType(truthy=["Y"], falsey=["N"])

    series = pd.Series(["True"])

    with pytest.raises(ValueError, match="^Invalid value found in column"):
        bool_converter.convert_column(series)


def test_converting_ategorical_data_type_raises_if_value_is_invalid():
    categorical_converter = CategoricalType(categories={"Upscale": ["Upscale Class"]})

    series = pd.Series(["Other"])

    with pytest.raises(ValueError, match="^Invalid values found in column"):
        categorical_converter.convert_column(series)


def test_converting_categorical_data_type_normalizes_values():
    categorical_converter = CategoricalType(
        categories={"Upscale": ["Upscale Class"], "Midscale": ["Midscale Class"]}
    )

    series = pd.Series(["Upscale Class", "Midscale Class"])

    converted = categorical_converter.convert_column(series)

    expected = pd.Series(["Upscale", "Midscale"])
    pd.testing.assert_series_equal(converted, expected)


def test_converting_categorical_data_type_keeps_values_already_having_category_name():
    categorical_converter = CategoricalType(
        categories={"Upscale": ["Upscale Class"], "Midscale": ["Midscale Class"]}
    )

    series = pd.Series(["Upscale Class", "Upscale", "Midscale"])

    converted = categorical_converter.convert_column(series)

    expected = pd.Series(["Upscale", "Upscale", "Midscale"])
    pd.testing.assert_series_equal(converted, expected)
