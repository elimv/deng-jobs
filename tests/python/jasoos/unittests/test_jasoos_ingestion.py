import boto3
import moto
import pandas as pd
import pytest
import os
from click.testing import CliRunner
from datetime import datetime
from pytest_snowflake.mock_snowflake import MockSnowflake
from typing import List

from python.jasoos import ingest_s3_event_log_to_snowflake
from tests.python.jasoos.conftest import JasoosEvent

LAST_MODIFIED_QUERY_COLUMNS = ["REPORTER", "TOPIC", "VERSION", "MAX_DATE"]


def generate_dataframe_from_jasoos_events(jasoos_events: List[JasoosEvent]) -> pd.DataFrame:
    dataframe_records = []
    for event in jasoos_events:
        dataframe_records.append(
            {
                "TIMESTAMPS": event.timestamp,
                "MESSAGE_ID": event.message_id,
                "REPORTER": event.reporter,
                "TOPIC": event.topic,
                "DATE_PREFIX": event.date_prefix,
                "EVENT_STR": event.event_str,
                "LAST_MODIFIED_S3_DATETIME_UTC": event.s3_last_modified,
                "S3_KEY": event.s3_key,
                "VERSION": event.version,
            }
        )
    dataframe = pd.DataFrame.from_records(dataframe_records)
    return dataframe


def generate_latest_snowfake_dataframe_from_jasoos_events(jasoos_events: List[JasoosEvent]):
    dataframe_records = []
    for event in jasoos_events:
        dataframe_records.append(
            {
                "REPORTER": event.reporter,
                "TOPIC": event.topic,
                "VERSION": 1,
                "LAST_MODIFIED_S3_DATETIME_UTC": event.s3_last_modified,
            }
        )
    dataframe = pd.DataFrame.from_records(dataframe_records)
    dataframe = (
        dataframe.groupby(["REPORTER", "TOPIC", "VERSION"])
        .agg(MAX_DATE=("LAST_MODIFIED_S3_DATETIME_UTC", "max"))
        .reset_index()
    )
    return dataframe


def find_bucket_events_with_same_timestamp_as_s3_events(
    events_in_bucket: pd.DataFrame, events_to_load: pd.DataFrame
) -> pd.DataFrame:
    events_to_load_min_agg_df = (
        events_to_load.groupby(["REPORTER", "TOPIC", "VERSION"])
        .agg(MIN_DATE=("LAST_MODIFIED_S3_DATETIME_UTC", "min"))
        .reset_index()
    )
    result_df = pd.DataFrame()
    for _, row in events_to_load_min_agg_df.iterrows():
        index_array = (
            (events_in_bucket["REPORTER"] == row["REPORTER"])
            & (events_in_bucket["TOPIC"] == row["TOPIC"])
            & (events_in_bucket["VERSION"] == row["VERSION"])
            & (events_in_bucket["LAST_MODIFIED_S3_DATETIME_UTC"] == row["MIN_DATE"])
        )
        overlapping_bucket_events = events_in_bucket[index_array]
        result_df = pd.concat([result_df, overlapping_bucket_events])
    return result_df


def populate_bucket_with_events(
    s3_bucket: boto3.resources.base.ServiceResource, jasoos_events: List[JasoosEvent]
) -> None:
    for event in jasoos_events:
        s3_bucket.put_object(Bucket=s3_bucket.name, Body=event.event_bytes, Key=event.s3_key)
        key = (
            moto.s3.models.s3_backends["123456789012"]["global"]
            .buckets[s3_bucket.name]
            .keys[event.s3_key]
        )
        key.last_modified = event.s3_last_modified


@pytest.fixture()
def snowfake_with_no_data(snowfake: MockSnowflake, last_modified_query):
    dataframe = pd.DataFrame(columns=LAST_MODIFIED_QUERY_COLUMNS)
    snowfake.register_query_from_dataframe(
        query=last_modified_query, dataframe=dataframe, params=[os.environ["SNOWFLAKE_TABLE"]]
    )
    return snowfake


def test_all_events_get_ingested_when_no_data_in_snowflake(
    snowfake_with_no_data,
    bucket_event_populator,
    mock_s3_bucket,
    jasoos_event_list_generator_factory,
    mocker,
):
    jasoos_events = jasoos_event_list_generator_factory(
        datetime(2023, 10, 14, 0, 0, 0), datetime(2023, 10, 14, 1, 0, 0), 50
    )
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


def test_events_with_eq_or_greater_timestamp_get_ingested_when_data_exists_in_snowflake(
    snowfake,
    mock_s3_bucket,
    bucket_event_populator,
    jasoos_event_list_generator_factory,
    mocker,
    last_modified_query,
):
    jasoos_events: List[JasoosEvent] = jasoos_event_list_generator_factory(
        datetime(2023, 10, 20, 0, 0, 0), datetime(2023, 10, 20, 0, 0, 10), 500
    )
    bucket_event_populator(mock_s3_bucket, jasoos_events)
    latest_datetimes_dataframe = generate_latest_snowfake_dataframe_from_jasoos_events(
        jasoos_events
    )
    jasoos_events_new: List[JasoosEvent] = jasoos_event_list_generator_factory(
        datetime(2023, 10, 20, 0, 0, 10), datetime(2023, 10, 20, 0, 0, 20), 1000
    )
    bucket_event_populator(mock_s3_bucket, jasoos_events_new)
    snowfake.register_query_from_dataframe(
        query=last_modified_query,
        dataframe=latest_datetimes_dataframe,
        params=[os.environ["SNOWFLAKE_TABLE"]],
    )
    loader_spy = mocker.spy(ingest_s3_event_log_to_snowflake, "async_load_to_snowflake_from_queue")

    runner = CliRunner()
    result = runner.invoke(
        ingest_s3_event_log_to_snowflake.main,
        [
            "--bucket",
            "jasoos-main-production",
        ],
    )

    # these are the events that get pickup up again from S3 because they have the same timestamp
    same_timestamp_events = [
        event
        for event in jasoos_events
        if (event.s3_last_modified, os.path.dirname(event.s3_key))
        in [(event.s3_last_modified, os.path.dirname(event.s3_key)) for event in jasoos_events_new]
    ]

    assert result.exit_code == 0
    assert loader_spy.spy_return == len(jasoos_events_new) + len(same_timestamp_events)


def test_ignore_data_before_date_prunes_date_prefixes(
    snowfake_with_no_data,
    bucket_event_populator,
    mock_s3_bucket,
    jasoos_event_list_generator_factory,
    mocker,
):
    pre_cutoff_events = jasoos_event_list_generator_factory(
        datetime(2023, 10, 18, 0, 0, 0), datetime(2023, 10, 18, 0, 0, 10), 10
    )
    post_cutoff_events = jasoos_event_list_generator_factory(
        datetime(2023, 10, 20, 2, 0, 0), datetime(2023, 10, 20, 3, 0, 10), 10
    )
    bucket_event_populator(mock_s3_bucket, pre_cutoff_events + post_cutoff_events)
    loader_spy = mocker.spy(ingest_s3_event_log_to_snowflake, "async_load_to_snowflake_from_queue")

    runner = CliRunner()
    result = runner.invoke(
        ingest_s3_event_log_to_snowflake.main,
        ["--bucket", "jasoos-main-production", "--ignore-data-before-date", "2023-10-20"],
    )
    assert result.exit_code == 0
    assert loader_spy.spy_return == len(post_cutoff_events)


def test_s3_objects_landing_in_bucket_after_job_start_do_not_get_ingested(
    snowfake_with_no_data,
    mock_s3_bucket,
    bucket_event_populator,
    jasoos_event_list_generator_factory,
    mocker,
):
    jasoos_events_before_job_start = jasoos_event_list_generator_factory(
        datetime(2023, 10, 20, 0, 0, 0), datetime(2023, 10, 20, 1, 0, 0), 50
    )
    jasoos_events_after_job_start = jasoos_event_list_generator_factory(
        datetime(2023, 10, 20, 4, 21, 0), datetime(2023, 10, 20, 5, 0, 0), 50
    )
    bucket_event_populator(
        mock_s3_bucket, jasoos_events_before_job_start + jasoos_events_after_job_start
    )

    loader_spy = mocker.spy(ingest_s3_event_log_to_snowflake, "async_load_to_snowflake_from_queue")
    runner = CliRunner()
    result = runner.invoke(
        ingest_s3_event_log_to_snowflake.main,
        ["--bucket", "jasoos-main-production", "--data-interval-end", "2023-10-20T04:20:00+0000"],
    )
    assert result.exit_code == 0
    assert loader_spy.spy_return == len(jasoos_events_before_job_start)


def test_snowflake_loader_flushes_partial_batch(
    snowfake_with_no_data,
    bucket_event_populator,
    mock_s3_bucket,
    jasoos_event_list_generator_factory,
    mocker,
    monkeypatch,
):
    jasoos_events = jasoos_event_list_generator_factory(
        datetime(2023, 10, 20, 0, 0, 0), datetime(2023, 10, 20, 1, 0, 0), 50
    )
    monkeypatch.setattr("python.jasoos.async_snowflake.async_snowflake_loader.BATCH_SIZE", 35)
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
