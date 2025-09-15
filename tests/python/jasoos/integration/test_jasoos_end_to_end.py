import os
import pytest
from click.testing import CliRunner
from datetime import datetime

from python.jasoos import ingest_s3_event_log_to_snowflake
from tests.python.jasoos.unittests.test_jasoos_ingestion import (
    generate_latest_snowfake_dataframe_from_jasoos_events,
)


def get_target_table_row_count(sonder_snowflake):
    database = os.environ["SNOWFLAKE_DATABASE"]
    schema = os.environ["SNOWFLAKE_SCHEMA"]
    table = os.environ["SNOWFLAKE_TABLE"]
    query = f"SELECT COUNT(*) AS ROW_COUNT FROM {database}.{schema}.{table}"
    result = sonder_snowflake.ret_query(query)
    return result[0]["ROW_COUNT"]


@pytest.mark.live_snowflake
def test_jasoos_ingestion_with_live_snowflake(
    mock_s3_bucket,
    jasoos_event_list_generator_factory,
    bucket_event_populator,
    mocker,
    prepare_environment,
    set_up_testing_database,
    sonder_runner_snowflake,
):
    assert os.getenv("SNOWFLAKE_DATABASE").startswith("JASOOS_TEST")
    all_jasoos_events = []
    jasoos_events = jasoos_event_list_generator_factory(
        datetime(2023, 10, 14, 0, 0, 0), datetime(2023, 10, 14, 1, 0, 0), 50
    )
    all_jasoos_events += jasoos_events
    bucket_event_populator(mock_s3_bucket, jasoos_events)

    loader_spy = mocker.spy(ingest_s3_event_log_to_snowflake, "async_load_to_snowflake_from_queue")
    runner = CliRunner()
    result = runner.invoke(
        ingest_s3_event_log_to_snowflake.main,
        [
            "--bucket",
            "jasoos-main-production",
        ],
    )
    assert result.exit_code == 0
    assert loader_spy.spy_return == len(jasoos_events)
    assert get_target_table_row_count(sonder_runner_snowflake) == len(all_jasoos_events)

    # create another event load

    loader_spy.reset_mock()

    jasoos_events_2 = jasoos_event_list_generator_factory(
        datetime(2023, 10, 15, 0, 0, 0), datetime(2023, 10, 15, 0, 0, 0), 50
    )
    all_jasoos_events += jasoos_events_2
    bucket_event_populator(mock_s3_bucket, jasoos_events_2)
    runner = CliRunner()
    result = runner.invoke(
        ingest_s3_event_log_to_snowflake.main,
        [
            "--bucket",
            "jasoos-main-production",
        ],
    )

    assert result.exit_code == 0
    # check that we ingested all events that are equal or greater than the timestamp
    # of last loaded events
    assert loader_spy.spy_return == len(jasoos_events_2) + len(
        generate_latest_snowfake_dataframe_from_jasoos_events(jasoos_events)
    )
    # confirm Snowflake properly dedupes previously ingested events
    assert get_target_table_row_count(sonder_runner_snowflake) == len(all_jasoos_events)
