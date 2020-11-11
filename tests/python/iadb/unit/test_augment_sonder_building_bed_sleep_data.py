import pandas as pd
import pytest

from python.iadb.augment_sonder_building_bed_sleep_data import extract_columns


def test_extract_columns_properly_aligns_data():
    building_df = pd.DataFrame(
        columns=["building_id", "report_date", "city"],
        data=[
            [1, "2020-10-01", "Montreal"],
            [2, "2020-10-01", "New York"],
            [1, "2020-11-01", "Montreal"],
        ],
    )
    additional_data = pd.DataFrame(
        columns=["building_id", "score_1", "score_2", "score_3"],
        data=[[2, 1.2, 2.2, 3.2], [1, 1.1, 2.1, 3.1]],
    )

    join_on = "building_id"
    columns_to_include = ["score_1", "score_3"]

    extracted_columns = extract_columns(
        building_df, additional_data, columns_to_include=columns_to_include, join_on=join_on
    )

    expected_extracted_columns = pd.DataFrame(
        columns=["score_1", "score_3"], data=[[1.1, 3.1], [1.2, 3.2], [1.1, 3.1]]
    )

    pd.testing.assert_frame_equal(extracted_columns, expected_extracted_columns)


def test_extract_columns_fills_with_none_if_building_has_no_match_in_additional_data():
    building_df = pd.DataFrame(
        columns=["building_id", "report_date", "city"],
        data=[
            [1, "2020-10-01", "Montreal"],
            [2, "2020-10-01", "New York"],
            [3, "2020-10-01", "London"],
            [1, "2020-11-01", "Montreal"],
        ],
    )
    additional_data = pd.DataFrame(
        columns=["building_id", "score_1", "score_2", "score_3"],
        data=[[2, 1.2, 2.2, 3.2], [1, 1.1, 2.1, 3.1]],
    )

    join_on = "building_id"
    columns_to_include = ["score_1", "score_3"]

    extracted_columns = extract_columns(
        building_df, additional_data, columns_to_include=columns_to_include, join_on=join_on
    )

    expected_extracted_columns = pd.DataFrame(
        columns=["score_1", "score_3"], data=[[1.1, 3.1], [1.2, 3.2], [None, None], [1.1, 3.1]]
    )

    pd.testing.assert_frame_equal(extracted_columns, expected_extracted_columns)


def test_extract_columns_raises_error_if_additional_data_join_on_column_has_duplicates():
    building_df = pd.DataFrame(
        columns=["building_id", "report_date", "city"],
        data=[
            [1, "2020-10-01", "Montreal"],
            [2, "2020-10-01", "New York"],
            [3, "2020-10-01", "London"],
            [1, "2020-11-01", "Montreal"],
        ],
    )
    additional_data = pd.DataFrame(
        columns=["building_id", "score_1", "score_2", "score_3"],
        data=[[2, 1.2, 2.2, 3.2], [1, 1.1, 2.1, 3.1], [1, 10.1, 12.1, 13.1]],
    )

    join_on = "building_id"
    columns_to_include = ["score_1", "score_3"]

    with pytest.raises(ValueError):
        extract_columns(
            building_df, additional_data, columns_to_include=columns_to_include, join_on=join_on
        )
