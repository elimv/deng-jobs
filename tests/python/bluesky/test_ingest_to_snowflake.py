import gnupg
import hashlib
import moto
import os
import pytest
import tempfile
import uuid
from datetime import date, datetime
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from typing import Any, Generator, Literal

from python.bluesky.errors import IngestionException
from python.bluesky.ingest_to_snowflake import ingest_to_snowflake
from python.bluesky.move_report_from_email_s3 import move_report_from_ses_s3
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
    monkeypatch.setenv("SNOWFLAKE_WAREHOUSE", "DATA_XS")


@pytest.fixture()
def sonder_creator_snowflake() -> Generator[SonderSnowflake, Any, None]:
    with SonderSnowflake(
        user=os.environ["SNOWFLAKE_CI_TEST_USER"],
        password=os.environ["SNOWFLAKE_CI_TEST_PASSWORD"],
        warehouse="DATA_XS",
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=CREATOR_ROLE,
    ) as sonder_snowflake:
        yield sonder_snowflake


@pytest.fixture()
def sonder_runner_snowflake(monkeypatch) -> Generator[SonderSnowflake, Any, None]:
    monkeypatch.setenv("SNOWFLAKE_USER", os.environ["SNOWFLAKE_CI_TEST_USER"])
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", os.environ["SNOWFLAKE_CI_TEST_PASSWORD"])
    monkeypatch.setenv("SNOWFLAKE_ROLE", RUNNER_ROLE)

    with SonderSnowflake(
        user=os.environ["SNOWFLAKE_CI_TEST_USER"],
        password=os.environ["SNOWFLAKE_CI_TEST_PASSWORD"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=RUNNER_ROLE,
        warehouse="DATA_XS",
    ) as sonder_snowflake:
        yield sonder_snowflake


@pytest.fixture()
def set_up_testing_database(
    sonder_creator_snowflake, prepare_environment
) -> Generator[tuple[str, Literal["BLUESKY"]], Any, None]:
    database_suffix = (
        f"{datetime.now().strftime('%Y%b%dT%Hh%Mm%Ss')}_{str(uuid.uuid4()).split('-')[-1]}"
    )
    database_name = f"BLUESKY_INGESTION_TEST_{database_suffix}".upper()
    schema_name = "BLUESKY"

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

    yield database_name, schema_name  # type: ignore

    drop_database_query = f"DROP DATABASE {database_name}"
    sonder_creator_snowflake.execute(drop_database_query)


def assert_table_size(sonder_snowflake, table_name, expected_size):
    result = sonder_snowflake.ret_query(sql=f"SELECT COUNT(*) FROM {table_name}")
    assert result[0]["COUNT(*)"] == expected_size


def test_ingestion_fails_for_unsupported_suffixes(
    mock_s3,
    set_up_testing_database,
    rna_report_factory,
    cli_runner,
    clear_loggers,
    monkeypatch,
    sonder_runner_snowflake,
    report_config_factory,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    assert snowflake_database.startswith("BLUESKY_INGESTION_TEST")

    rna_report = rna_report_factory(report_date=date(2024, 12, 5), report_name="reservation")
    snowflake_table = rna_report.name.upper()
    report_config = report_config_factory(
        name="reservation",
        type="oracle_rna",
        # This is the Sonder bucket from which the report is ingested into Snowflake
        # Not to be confused with the bucket where the report is stored before being moved
        # to Sonder's S3
        source_bucket="sonder",
        destination_database=snowflake_database,
        destination_schema=snowflake_schema,
        destination_table=snowflake_table,
        columns=[column for column in rna_report.report_data.columns],
    )
    report_config.write_yaml_to_report_file_path()

    # seed marriott report into sonder bucket as a .doc file
    mock_s3.create_bucket(Bucket="sonder")
    mock_s3.put_object(
        Bucket="sonder",
        Key=Path(rna_report.target_key).with_suffix(".doc").as_posix(),
        Body=rna_report.report_data.to_csv(),
    )

    with pytest.raises(IngestionException, match="Unsupported file format: doc"):
        cli_runner.invoke(
            ingest_to_snowflake,
            [
                "--report-name",
                rna_report.name,
                "--report-type",
                "oracle_rna",
                "--report-date",
                rna_report.date.strftime("%Y-%m-%d"),
                "--environment",
                "development",
            ],
            catch_exceptions=False,
        )


def test_ingest_fdf_to_snowflake_with_live_snowflake(
    mock_s3,
    marriott_fdf_report_factory,
    set_up_testing_database,
    sonder_runner_snowflake,
    cli_runner,
    clear_loggers,
    report_config_factory,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    assert snowflake_database.startswith("BLUESKY_INGESTION_TEST")

    marriott_report = marriott_fdf_report_factory(
        source_bucket_name="marriott",
        report_date=date(2024, 12, 5),
        feed_name="reservation",
        owner_id="12345",
    )
    snowflake_table = marriott_report.name.upper()
    report_config = report_config_factory(
        name="reservation",
        type="marriott_fdf",
        # This is the Sonder bucket from which the report is ingested into Snowflake
        # Not to be confused with the bucket where the report is stored before being moved
        # to Sonder's S3
        source_bucket="sonder",
        destination_database=snowflake_database,
        destination_schema=snowflake_schema,
        destination_table=snowflake_table,
        columns=[column for column in marriott_report.report_data.columns],
    )
    report_config.write_yaml_to_report_file_path()

    # seed marriott report into marriott bucket
    mock_s3.create_bucket(Bucket="marriott")
    mock_s3.create_bucket(Bucket="sonder")
    mock_s3.put_object(
        Bucket=marriott_report.source_bucket,
        Key=marriott_report.source_key,
        Body=marriott_report.report_data.to_csv(),
    )

    # move marriott report to sonder bucket
    sync_result = cli_runner.invoke(
        sync_files,
        [
            "--source-prefix",
            "reservation",
            "--feed-name",
            marriott_report.name,
            "--report-date",
            marriott_report.date.strftime("%Y-%m-%d"),
            "--owner-id",
            marriott_report.owner_id,
            "--source-bucket",
            "marriott",
            "--target-bucket",
            "sonder",
        ],
    )
    assert sync_result.exit_code == 0, sync_result.output

    # ingest marriott report into snowflake
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            marriott_report.name,
            "--report-type",
            "marriott_fdf",
            "--report-date",
            marriott_report.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )
    assert ingest_result.exit_code == 0, sync_result.output

    # assert table created with data
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 2)

    # run ingestions again to ensure no duplicates
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            marriott_report.name,
            "--report-type",
            "marriott_fdf",
            "--report-date",
            marriott_report.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )

    assert ingest_result.exit_code == 0, sync_result.output
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 2)

    # add additional report to marriott bucket
    marriott_report_2 = marriott_fdf_report_factory(
        source_bucket_name="marriott",
        report_date=date(2024, 12, 6),
        feed_name="reservation",
        owner_id="12345",
    )

    mock_s3.put_object(
        Bucket=marriott_report_2.source_bucket,
        Key=marriott_report_2.source_key,
        Body=marriott_report_2.report_data.to_csv(),
    )
    # move marriott report to sonder bucket
    sync_result = cli_runner.invoke(
        sync_files,
        [
            "--source-prefix",
            "reservation",
            "--feed-name",
            marriott_report_2.name,
            "--report-date",
            marriott_report_2.date.strftime("%Y-%m-%d"),
            "--owner-id",
            marriott_report_2.owner_id,
            "--source-bucket",
            marriott_report_2.source_bucket,
            "--target-bucket",
            "sonder",
        ],
    )
    assert sync_result.exit_code == 0, sync_result.output

    # ingest marriott report into snowflake
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            marriott_report_2.name,
            "--report-type",
            "marriott_fdf",
            "--report-date",
            marriott_report_2.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )
    assert ingest_result.exit_code == 0, sync_result.output
    # assert table updated with new data
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 4)


def test_ingest_oracle_rna_from_sftp_to_snowflake_with_live_snowflake(
    mock_s3,
    cli_runner,
    rna_report_factory,
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
    monkeypatch,
    report_config_factory,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    assert snowflake_database.startswith("BLUESKY_INGESTION_TEST")

    rna_report = rna_report_factory(report_name="reservations", report_date=date(2024, 12, 5))

    snowflake_table = rna_report.name.upper()

    # seed rna report into sftp bucket
    mock_s3.create_bucket(Bucket="rna_sftp_bucket")
    mock_s3.create_bucket(Bucket="sonder")
    mock_s3.put_object(
        Bucket="rna_sftp_bucket",
        Key=rna_report.source_key,
        Body=rna_report.report_data.to_xlsx(),
    )

    # patch the last modified date of the s3 object
    key = (
        moto.s3.models.s3_backends["123456789012"]["global"]
        .buckets["rna_sftp_bucket"]
        .keys[rna_report.source_key]
    )
    key.last_modified = datetime.combine(rna_report.date, datetime.min.time())

    # move rna report to sonder bucket
    source_bucket = "rna_sftp_bucket"
    monkeypatch.setenv("SOURCE_BUCKET", source_bucket)
    mock_s3.create_bucket(Bucket=source_bucket)

    source_prefix = "test"
    monkeypatch.setenv("SOURCE_PREFIX", source_prefix)

    destination_bucket = "sonder_rna_bucket"
    mock_s3.create_bucket(Bucket=destination_bucket)
    monkeypatch.setenv("DESTINATION_BUCKET", destination_bucket)

    move_result = cli_runner.invoke(
        move_rna_from_s3_sftp,
        [
            "--report-file-name",
            f"{rna_report.name}.csv",
        ],
    )

    assert move_result.exit_code == 0, move_result.output

    report_config = report_config_factory(
        name="reservations",
        type="oracle_rna",
        # This is the Sonder bucket from which the report is ingested into Snowflake
        # Not to be confused with the bucket where the report is stored before being moved
        # to Sonder's S3
        source_bucket="sonder_rna_bucket",
        destination_database=snowflake_database,
        destination_schema=snowflake_schema,
        destination_table=snowflake_table,
        columns=[column for column in rna_report.report_data.columns],
    )
    report_config.write_yaml_to_report_file_path()

    # ingest rna report into snowflake
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            rna_report.name,
            "--report-type",
            "oracle_rna",
            "--report-date",
            rna_report.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )

    assert ingest_result.exit_code == 0, ingest_result.output
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 3)

    # attempt to ingest the same data again
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            rna_report.name,
            "--report-type",
            "oracle_rna",
            "--report-date",
            rna_report.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )

    assert ingest_result.exit_code == 0, ingest_result.output
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 3)

    # add additional report to sftp bucket
    rna_report_2 = rna_report_factory(report_name="reservations", report_date=date(2024, 12, 6))
    mock_s3.put_object(
        Bucket="rna_sftp_bucket",
        Key=rna_report_2.source_key,
        Body=rna_report_2.report_data.to_xlsx(),
    )
    # patch the last modified date of the s3 object
    key = (
        moto.s3.models.s3_backends["123456789012"]["global"]
        .buckets["rna_sftp_bucket"]
        .keys[rna_report_2.source_key]
    )
    key.last_modified = datetime.combine(rna_report_2.date, datetime.min.time())

    # move rna report to sonder bucket
    move_result = cli_runner.invoke(
        move_rna_from_s3_sftp,
        [
            "--report-file-name",
            f"{rna_report_2.name}.csv",
        ],
    )
    assert move_result.exit_code == 0, move_result.output

    # ingest rna report into snowflake
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            rna_report_2.name,
            "--report-type",
            "oracle_rna",
            "--report-date",
            rna_report_2.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )
    assert ingest_result.exit_code == 0, ingest_result.output
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 6)


def test_ingest_supplementary_report_from_ses_email_to_snowflake_with_live_snowflake(
    mock_s3,
    marriott_supplementary_report_factory_not_encrypted,
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
    report_config_factory,
    monkeypatch,
    cli_runner,
    marriott_supplementary_report_to_email_converter,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    assert snowflake_database.startswith("BLUESKY_INGESTION_TEST")

    source_bucket = "supplementary_ses_bucket"
    monkeypatch.setenv("SOURCE_BUCKET", source_bucket)
    mock_s3.create_bucket(Bucket=source_bucket)
    source_prefix = "test"
    monkeypatch.setenv("SOURCE_PREFIX", source_prefix)

    destination_bucket = "sonder_datalake_bucket"
    mock_s3.create_bucket(Bucket=destination_bucket)
    monkeypatch.setenv("DESTINATION_BUCKET", destination_bucket)

    report = marriott_supplementary_report_factory_not_encrypted(
        source_bucket_name="marriott",
        report_date=date(2024, 12, 5),
        feed_name="test",
        owner_id="12345",
    )

    snowflake_table = report.name.upper()

    # seed rna email into SES bucket
    email_object = marriott_supplementary_report_to_email_converter(report)
    email_key = f"{source_prefix}/{hashlib.sha256(email_object.as_bytes()).hexdigest()}"
    mock_s3.create_bucket(Bucket="supplementary_ses_bucket")
    mock_s3.create_bucket(Bucket="sonder")
    mock_s3.put_object(
        Bucket=source_bucket,
        Key=email_key,
        Body=email_object.as_bytes(),
    )
    key = (
        moto.s3.models.s3_backends["123456789012"]["global"].buckets[source_bucket].keys[email_key]
    )
    key.last_modified = datetime.combine(report.date, datetime.min.time())

    # move rna report to sonder bucket

    move_result = cli_runner.invoke(
        move_report_from_ses_s3,
        [
            "--report-name",
            report.name,
            "--report-date",
            report.date.strftime("%Y-%m-%d"),
        ],
    )

    assert move_result.exit_code == 0, move_result.output

    # create report config yaml

    report_config = report_config_factory(
        name="test",
        type="marriott_supplementary",
        # This is the Sonder bucket from which the report is ingested into Snowflake
        # Not to be confused with the bucket where the report is stored before being moved
        # to Sonder's S3
        source_bucket=destination_bucket,
        destination_database=snowflake_database,
        destination_schema=snowflake_schema,
        destination_table=snowflake_table,
        columns=[column for column in report.report_data.columns],
    )
    report_config.write_yaml_to_report_file_path()

    # ingest rna report into snowflake
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            report.name,
            "--report-type",
            "marriott_supplementary",
            "--report-date",
            report.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )

    assert ingest_result.exit_code == 0, ingest_result.output
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 2)


@pytest.mark.skip(
    reason="Skipping test until we have a way to test encryption without it randomely failing"
)
def test_ingest_marriott_supplementary_report_with_encryption_to_snowflake_with_live_snowflake(
    mock_s3,
    marriott_supplementary_report_factory_encrypted,
    set_up_testing_database,
    sonder_runner_snowflake,
    cli_runner,
    clear_loggers,
    report_config_factory,
    gpg_key_pair,
    monkeypatch,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    assert snowflake_database.startswith("BLUESKY_INGESTION_TEST")

    marriott_supplementary_report = marriott_supplementary_report_factory_encrypted(
        source_bucket_name="marriott",
        report_date=date(2024, 12, 5),
        feed_name="seasonal_rates",
        owner_id="12345",
    )
    snowflake_table = marriott_supplementary_report.name.upper()
    report_config = report_config_factory(
        name="seasonal_rates",
        type="marriott_supplementary",
        # This is the Sonder bucket from which the report is ingested into Snowflake
        # Not to be confused with the bucket where the report is stored before being moved
        # to Sonder's S3
        source_bucket="sonder",
        destination_database=snowflake_database,
        destination_schema=snowflake_schema,
        destination_table=snowflake_table,
        columns=[column for column in marriott_supplementary_report.report_data.columns],
    )
    report_config.write_yaml_to_report_file_path()

    # seed marriott supplementary report into marriott bucket
    mock_s3.create_bucket(Bucket="marriott")
    mock_s3.create_bucket(Bucket="sonder")

    # use the GPG key pair to encrypt the report data
    public_key, private_key = gpg_key_pair

    # mock the private key retrieval
    monkeypatch.setattr("python.bluesky.sync_s3_buckets._get_private_key", lambda: private_key)

    # encrypt the report data using the public key
    with tempfile.TemporaryDirectory() as temp_dir:
        gpg = gnupg.GPG(gnupghome=temp_dir)
        gpg.import_keys(public_key)

        report_content = marriott_supplementary_report.report_data.to_csv(separator="|")

        encrypted_data = gpg.encrypt(
            report_content,
            recipients=["test@example.com"],
            always_trust=True,
        )

        assert encrypted_data.ok, f"Encryption failed: {encrypted_data.status}"

    mock_s3.put_object(
        Bucket=marriott_supplementary_report.source_bucket,
        Key=marriott_supplementary_report.source_key,
        Body=str(encrypted_data).encode("utf-8"),
    )

    # move marriott supplementary report to sonder bucket
    sync_result = cli_runner.invoke(
        sync_files,
        [
            "--feed-name",
            marriott_supplementary_report.name,
            "--report-date",
            marriott_supplementary_report.date.strftime("%Y-%m-%d"),
            "--owner-id",
            marriott_supplementary_report.owner_id,
            "--source-bucket",
            "marriott",
            "--target-bucket",
            "sonder",
            "--is-encrypted",
            "--is-supplementary-report",
        ],
    )
    assert sync_result.exit_code == 0, sync_result.output

    # ingest marriott suplementary report into snowflake
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            marriott_supplementary_report.name,
            "--report-type",
            "marriott_supplementary",
            "--report-date",
            marriott_supplementary_report.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )
    assert ingest_result.exit_code == 0, sync_result.output

    # assert table created with data
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 2)

    # run ingestions again to ensure no duplicates
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            marriott_supplementary_report.name,
            "--report-type",
            "marriott_supplementary",
            "--report-date",
            marriott_supplementary_report.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )

    assert ingest_result.exit_code == 0, sync_result.output
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 2)

    # add additional report to marriott bucket
    marriott_supplementary_report_2 = marriott_supplementary_report_factory_encrypted(
        source_bucket_name="marriott",
        report_date=date(2024, 12, 6),
        feed_name="seasonal_rates",
        owner_id="12345",
    )

    # encrypt the report data using the public key
    with tempfile.TemporaryDirectory() as temp_dir:
        gpg = gnupg.GPG(gnupghome=temp_dir)
        gpg.import_keys(public_key)

        report_content = marriott_supplementary_report_2.report_data.to_csv(separator="|")

        encrypted_data = gpg.encrypt(
            report_content,
            recipients=["test@example.com"],
            always_trust=True,
        )

        assert encrypted_data.ok, f"Encryption failed: {encrypted_data.status}"

    mock_s3.put_object(
        Bucket=marriott_supplementary_report_2.source_bucket,
        Key=marriott_supplementary_report_2.source_key,
        Body=str(encrypted_data).encode("utf-8"),
    )

    # move marriott suplementary report to sonder bucket
    sync_result = cli_runner.invoke(
        sync_files,
        [
            "--feed-name",
            marriott_supplementary_report_2.name,
            "--report-date",
            marriott_supplementary_report_2.date.strftime("%Y-%m-%d"),
            "--owner-id",
            marriott_supplementary_report_2.owner_id,
            "--source-bucket",
            "marriott",
            "--target-bucket",
            "sonder",
            "--is-encrypted",
            "--is-supplementary-report",
        ],
    )
    assert sync_result.exit_code == 0, sync_result.output

    # ingest marriott suplementary report into snowflake
    ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            marriott_supplementary_report_2.name,
            "--report-type",
            "marriott_supplementary",
            "--report-date",
            marriott_supplementary_report_2.date.strftime("%Y-%m-%d"),
            "--environment",
            "development",
        ],
    )
    assert ingest_result.exit_code == 0, sync_result.output
    # assert table updated with new data
    assert_table_size(sonder_runner_snowflake, report_config.target_table_fqn, 4)
