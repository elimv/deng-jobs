import pandas as pd
from click.testing import CliRunner

from python.iadb import combine_sonder_building_features_with_third_party_data as combine_buildings
from python.iadb import queries


def test_end_to_end(
    mocked_sonder_snowflake,
    s3_connection,
    test_bucket_name,
    aggregated_building_data,
    walkscore_data,
    trulia_neighborhood_data,
    sonder_airbnb_review_data,
    sonder_building_feature_data,
    combined_building_and_feature_data,
):
    # Put data to S3
    s3_connection.put_dataframe_to_s3_as_csv(
        aggregated_building_data,
        bucket=test_bucket_name,
        key="investment_analyst_database/sonder_forecasting/sonder-building-bed-sleep-aggregation.csv",
    )

    # Register queries
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder walkscores"), df=walkscore_data
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder trulia neighborhood"), df=trulia_neighborhood_data
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder airbnb reviews aggregated by building-bed-sleep"),
        df=sonder_airbnb_review_data,
    )
    mocked_sonder_snowflake.register(
        query=queries.get_query("sonder building features"), df=sonder_building_feature_data
    )

    runner = CliRunner()
    result = runner.invoke(combine_buildings.main, catch_exceptions=False)
    assert result.exit_code == 0

    # Get data from S3
    retrieved = s3_connection.get_object(
        Bucket=test_bucket_name,
        Key="investment_analyst_database/sonder_forecasting/"
        "sonder-building-bed-sleep-aggregation-with-additional-features.csv",
    )
    retrieved_df = pd.read_csv(
        retrieved["Body"],
        parse_dates=[
            "first_unit_live_date",
            "latest_unit_live_date",
            "first_unit_approx_dead_date",
            "latest_unit_approx_dead_date",
            "report_date",
        ],
    )

    # Verify data is as expected
    pd.testing.assert_frame_equal(retrieved_df, combined_building_and_feature_data)
