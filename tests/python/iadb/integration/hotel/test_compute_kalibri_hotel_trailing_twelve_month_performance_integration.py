import pandas as pd
import pathlib
from click.testing import CliRunner

import python.iadb.hotel.compute_str_hotel_trailing_twelve_month_performance as str_performance
from python.iadb import seasonality
from python.iadb.constants import Constants

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


def test_end_to_end(
    s3_connection,
    mocker,
    prepared_kalibri_hotel_compset_performance,
    seasonality_data,
    test_bucket_name,
):
    mocker.patch.object(
        seasonality,
        "query_seasonality_indices",
        return_value=seasonality_data,
    )
    s3_connection.create_bucket(Bucket=test_bucket_name)

    base_s3_key = Constants.kalibri_hotel_performance_base_s3_key

    key = f"{base_s3_key}/raw_data/2020-10/kalibri_hotel_compset_data.xlsx"
    test_file_path = RESOURCES_DIRECTORY / "kalibri_ATLGA_425_hotel_raw_data.xlsx"
    s3_connection.put_file_path_to_s3(str(test_file_path), bucket=test_bucket_name, key=key)

    configuration_path = (
        pathlib.Path(str_performance.__file__).parent
        / "compute_kalibri_hotel_trailing_twelve_month_performance_configurations.yaml"
    )
    runner = CliRunner()
    result = runner.invoke(
        str_performance.main,
        [
            "--config-file",
            str(configuration_path),
        ],
        catch_exceptions=False,
    )
    assert result.exit_code == 0

    # Data file is present and contents are what we expect
    retrieved_data = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/hotel_forecasting/kalibri/"
        "kalibri-hotel-performance.csv",
    )
    retrieved_df = pd.read_csv(retrieved_data["Body"], parse_dates=["reporting_month"])
    pd.testing.assert_frame_equal(retrieved_df, prepared_kalibri_hotel_compset_performance)
