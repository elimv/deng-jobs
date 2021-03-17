import pandas as pd
import pytest
from click.testing import CliRunner
from datetime import datetime

import python.iadb.hotel.smith_travel_research.extract_str_census_data as census_loader


@pytest.fixture
def extracted_census_data(createdon_datetime):
    return pd.DataFrame(
        data={
            "report_date": [datetime(year=2020, month=8, day=1)],
            "createdon": [createdon_datetime],
        }
    )


def test_end_to_end(
    s3_connection, test_bucket_name, extracted_census_data, freezer, createdon_datetime
):
    freezer.move_to(createdon_datetime)

    runner = CliRunner()
    result = runner.invoke(census_loader.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/hotel_forecasting/smith_travel_research/"
        "census/csv_extract/Pipeline_Existing_UnderRenovation_Database_US_August_2020.csv",
    )
    retrieved_df = pd.read_csv(
        retrieved["Body"],
        parse_dates=[
            "report_date",
            "createdon",
        ],
    )

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, extracted_census_data)
