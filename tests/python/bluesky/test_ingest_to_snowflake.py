import moto
import os
import pytest
import uuid
from click.testing import CliRunner
from datetime import date, datetime
from dengbase.sonder_snowflake import SonderSnowflake

from python.bluesky.ingest_to_snowflake import ingest_to_snowflake
from python.bluesky.move_rna_from_s3_sftp import move_rna_from_s3_sftp
from python.bluesky.sync_s3_buckets import sync_files

CREATOR_ROLE = "BLUESKY_INGESTION_INTEGRATION_TEST_CREATOR"
RUNNER_ROLE = "BLUESKY_INGESTION_INTEGRATION_TEST_RUNNER"


@pytest.fixture()
def clear_loggers():
    """Remove handlers from all loggers
    https://github.com/pytest-dev/pytest/issues/5502
    """

    import logging

    loggers = [logging.getLogger()] + list(logging.Logger.manager.loggerDict.values())
    for logger in loggers:
        handlers = getattr(logger, "handlers", [])
        for handler in handlers:
            logger.removeHandler(handler)


@pytest.fixture()
def prepare_environment(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_SCHEMA", "BLUESKY")
    database_suffix = (
        f"{datetime.now().strftime('%Y%b%dT%Hh%Mm%Ss')}_{str(uuid.uuid4()).split('-')[-1]}"
    )
    monkeypatch.setenv("SNOWFLAKE_DATABASE", f"BLUESKY_INGESTION_TEST_{database_suffix}".upper())
    monkeypatch.setenv("SNOWFLAKE_WAREHOUSE", "DATA_XS")


@pytest.fixture()
def sonder_creator_snowflake(prepare_environment):
    with SonderSnowflake(
        user=os.environ["SNOWFLAKE_CI_TEST_USER"],
        password=os.environ["SNOWFLAKE_CI_TEST_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=CREATOR_ROLE,
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
    ) as sonder_snowflake:
        yield sonder_snowflake


@pytest.fixture()
def sonder_runner_snowflake(prepare_environment, monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_USER", os.environ["SNOWFLAKE_CI_TEST_USER"])
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", os.environ["SNOWFLAKE_CI_TEST_PASSWORD"])
    monkeypatch.setenv("SNOWFLAKE_ROLE", RUNNER_ROLE)

    with SonderSnowflake(
        user=os.environ["SNOWFLAKE_CI_TEST_USER"],
        password=os.environ["SNOWFLAKE_CI_TEST_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=RUNNER_ROLE,
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
    ) as sonder_snowflake:
        yield sonder_snowflake


@pytest.fixture()
def set_up_testing_database(prepare_environment, sonder_creator_snowflake, monkeypatch):
    database_name = os.environ["SNOWFLAKE_DATABASE"]
    schema_name = os.environ["SNOWFLAKE_SCHEMA"]
    assert "BLUESKY_INGESTION_TEST" in database_name
    create_database_query = f"CREATE TRANSIENT DATABASE {database_name}"
    create_schema_query = f"CREATE TRANSIENT SCHEMA {database_name}.{schema_name}"

    sonder_creator_snowflake.execute(create_database_query)
    sonder_creator_snowflake.execute(create_schema_query)
    grants_sql = [
        f"GRANT USAGE ON DATABASE {database_name} TO ROLE {RUNNER_ROLE}",
        f"GRANT USAGE ON SCHEMA {database_name}.{schema_name} TO ROLE {RUNNER_ROLE}",
        f"GRANT CREATE TABLE ON SCHEMA {database_name}.{schema_name} TO ROLE {RUNNER_ROLE}",
    ]
    for grant in grants_sql:
        sonder_creator_snowflake.execute(grant)

    yield
    drop_database_query = f"DROP DATABASE {database_name}"
    sonder_creator_snowflake.execute(drop_database_query)


def assert_table_size(sonder_snowflake, table_name, expected_size):
    result = sonder_snowflake.ret_query(sql=f"SELECT COUNT(*) FROM {table_name}")
    assert result[0]["COUNT(*)"] == expected_size


def test_ingest_fdf_to_snowflake_with_live_snowflake(
    mock_s3,
    marriott_report_factory,
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
    monkeypatch,
):
    assert os.getenv("SNOWFLAKE_DATABASE").startswith("BLUESKY_INGESTION_TEST")
    monkeypatch.setenv("SNOWFLAKE_TABLE", "MARRIOTT_FDF")

    marriott_report = marriott_report_factory(
        source_bucket_name="marriott",
        report_date=date(2024, 12, 5),
        feed_name="reservation",
        owner_id="12345",
    )

    # seed marriott report into marriott bucket
    mock_s3.create_bucket(Bucket=marriott_report["source_bucket_name"])
    mock_s3.create_bucket(Bucket="sonder")
    mock_s3.put_object(
        Bucket=marriott_report["source_bucket_name"],
        Key=marriott_report["source_key"],
        Body=marriott_report["report_csv_body"],
    )

    # move marriott report to sonder bucket
    runner = CliRunner()
    sync_result = runner.invoke(
        sync_files,
        [
            "--feed-name",
            marriott_report["feed_name"],
            "--report-date",
            marriott_report["report_date"].strftime("%Y-%m-%d"),
            "--owner-id",
            marriott_report["owner_id"],
            "--source-bucket",
            marriott_report["source_bucket_name"],
            "--target-bucket",
            "sonder",
            "--marriott-aws-access-key-id",
            "test",
            "--marriott-aws-secret-access-key",
            "test",
            "--marriott-aws-default-region",
            "us-west-2",
        ],
    )
    assert sync_result.exit_code == 0

    # ingest marriott report into snowflake
    ingest_result = runner.invoke(
        ingest_to_snowflake,
        [
            "--report-type",
            "marriott_fdf",
            "--report-name",
            marriott_report["feed_name"],
            "--report-date",
            marriott_report["report_date"].strftime("%Y-%m-%d"),
            "--source-bucket",
            "sonder",
        ],
    )
    assert ingest_result.exit_code == 0

    # assert table created with data
    assert_table_size(sonder_runner_snowflake, "MARRIOTT_FDF", 2)

    # run ingestions again to ensure no duplicates
    ingest_result = runner.invoke(
        ingest_to_snowflake,
        [
            "--report-type",
            "marriott_fdf",
            "--report-name",
            marriott_report["feed_name"],
            "--report-date",
            marriott_report["report_date"].strftime("%Y-%m-%d"),
            "--source-bucket",
            "sonder",
        ],
    )

    assert ingest_result.exit_code == 0
    assert_table_size(sonder_runner_snowflake, "MARRIOTT_FDF", 2)

    # add additional report to marriott bucket
    marriott_report_2 = marriott_report_factory(
        source_bucket_name="marriott",
        report_date=date(2024, 12, 6),
        feed_name="reservation",
        owner_id="12345",
    )

    mock_s3.put_object(
        Bucket=marriott_report_2["source_bucket_name"],
        Key=marriott_report_2["source_key"],
        Body=marriott_report_2["report_csv_body"],
    )
    # move marriott report to sonder bucket
    sync_result = runner.invoke(
        sync_files,
        [
            "--feed-name",
            marriott_report_2["feed_name"],
            "--report-date",
            marriott_report_2["report_date"].strftime("%Y-%m-%d"),
            "--owner-id",
            marriott_report_2["owner_id"],
            "--source-bucket",
            marriott_report_2["source_bucket_name"],
            "--target-bucket",
            "sonder",
            "--marriott-aws-access-key-id",
            "test",
            "--marriott-aws-secret-access-key",
            "test",
            "--marriott-aws-default-region",
            "us-west-2",
        ],
    )
    assert sync_result.exit_code == 0

    # ingest marriott report into snowflake
    ingest_result = runner.invoke(
        ingest_to_snowflake,
        [
            "--report-type",
            "marriott_fdf",
            "--report-name",
            marriott_report_2["feed_name"],
            "--report-date",
            marriott_report_2["report_date"].strftime("%Y-%m-%d"),
            "--source-bucket",
            "sonder",
        ],
    )
    assert ingest_result.exit_code == 0
    # assert table updated with new data
    assert_table_size(sonder_runner_snowflake, "MARRIOTT_FDF", 4)


def test_ingest_oracle_rna_to_snowflake_with_live_snowflake(
    mock_s3,
    rna_report_factory,
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
    monkeypatch,
):
    assert os.getenv("SNOWFLAKE_DATABASE").startswith("BLUESKY_INGESTION_TEST")
    monkeypatch.setenv("SNOWFLAKE_TABLE", "ORACLE_RNA")
    rna_report = rna_report_factory(report_name="reservations", report_date=date(2024, 12, 5))

    # seed rna report into sftp bucket
    mock_s3.create_bucket(Bucket="rna_sftp_bucket")
    mock_s3.create_bucket(Bucket="sonder")
    mock_s3.put_object(
        Bucket="rna_sftp_bucket",
        Key=rna_report["source_key"],
        Body=rna_report["report_csv_body"],
    )

    # patch the last modified date of the s3 object
    key = (
        moto.s3.models.s3_backends["123456789012"]["global"]
        .buckets["rna_sftp_bucket"]
        .keys[rna_report["source_key"]]
    )
    key.last_modified = datetime.combine(rna_report["report_date"], datetime.min.time())

    # move rna report to sonder bucket
    runner = CliRunner()
    move_result = runner.invoke(
        move_rna_from_s3_sftp,
        [
            "--report-file-name",
            f"{rna_report['report_name']}.csv",
            "--source-bucket",
            "rna_sftp_bucket",
            "--source-prefix",
            "test",
            "--destination-bucket",
            "sonder",
        ],
    )

    assert move_result.exit_code == 0

    # ingest rna report into snowflake
    ingest_result = runner.invoke(
        ingest_to_snowflake,
        [
            "--report-type",
            "oracle_rna",
            "--report-name",
            rna_report["report_name"],
            "--report-date",
            rna_report["report_date"].strftime("%Y-%m-%d"),
            "--source-bucket",
            "sonder",
        ],
    )

    assert ingest_result.exit_code == 0
    assert_table_size(sonder_runner_snowflake, "ORACLE_RNA", 3)

    # attempt to ingest the same data again
    ingest_result = runner.invoke(
        ingest_to_snowflake,
        [
            "--report-type",
            "oracle_rna",
            "--report-name",
            rna_report["report_name"],
            "--report-date",
            rna_report["report_date"].strftime("%Y-%m-%d"),
            "--source-bucket",
            "sonder",
        ],
    )

    assert ingest_result.exit_code == 0
    assert_table_size(sonder_runner_snowflake, "ORACLE_RNA", 3)

    # add additional report to sftp bucket
    rna_report_2 = rna_report_factory(report_name="reservations", report_date=date(2024, 12, 6))
    mock_s3.put_object(
        Bucket="rna_sftp_bucket",
        Key=rna_report_2["source_key"],
        Body=rna_report_2["report_csv_body"],
    )
    # patch the last modified date of the s3 object
    key = (
        moto.s3.models.s3_backends["123456789012"]["global"]
        .buckets["rna_sftp_bucket"]
        .keys[rna_report_2["source_key"]]
    )
    key.last_modified = datetime.combine(rna_report_2["report_date"], datetime.min.time())

    # move rna report to sonder bucket
    move_result = runner.invoke(
        move_rna_from_s3_sftp,
        [
            "--report-file-name",
            f"{rna_report_2['report_name']}.csv",
            "--source-bucket",
            "rna_sftp_bucket",
            "--source-prefix",
            "test",
            "--destination-bucket",
            "sonder",
        ],
    )
    assert move_result.exit_code == 0

    # ingest rna report into snowflake
    ingest_result = runner.invoke(
        ingest_to_snowflake,
        [
            "--report-type",
            "oracle_rna",
            "--report-name",
            rna_report_2["report_name"],
            "--report-date",
            rna_report_2["report_date"].strftime("%Y-%m-%d"),
            "--source-bucket",
            "sonder",
        ],
    )
    assert ingest_result.exit_code == 0
    assert_table_size(sonder_runner_snowflake, "ORACLE_RNA", 6)
