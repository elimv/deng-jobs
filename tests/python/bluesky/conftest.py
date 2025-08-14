from dataclasses import dataclass, field

import boto3
import email
import email.message
import gnupg
import io
import os
import pandas
import pytest
import tempfile
import uuid
from click.testing import CliRunner
from datetime import date, datetime
from dengbase.sonder_snowflake import SonderSnowflake
from moto import mock_aws
from moto.server import ThreadedMotoServer
from time import sleep
from typing import Any, Dict, Generator, List, Literal, Optional, Protocol, TypedDict, TypeVar

import python.bluesky.sync_s3_buckets
from python.bluesky import (
    MARRIOTT_FDF_DESTINATION_PREFIX,
    MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX,
    ORACLE_RNA_DESTINATION_PREFIX,
    generate_destination_key,
)
from python.bluesky.models.bluesky_report import (
    BlueSkyReportConfig,
    Bucket,
    Column,
    Database,
    Destination,
    Source,
)
from python.bluesky.sync_s3_buckets import (
    generate_fdf_source_prefix,
    generate_supplementary_source_prefix,
    generate_target_prefix,
)


def generate_rna_source_key(source_prefix: str, report_file_name: str) -> str:
    return f"{source_prefix}/{report_file_name}"


@dataclass
class SampleReportData:
    columns: List[Column] = field(
        default_factory=lambda: [
            Column(name="date", type="varchar", description="date field"),
            Column(name="revenue", type="float", description="revenue field"),
            Column(name="occupancy", type="number", description="occupancy field"),
        ]
    )
    values: List[List[Any]] = field(
        default_factory=lambda: [["2024-12-05", 1000, 85], ["2024-12-06", 1200, 90]]
    )

    @property
    def as_dataframe(self) -> pandas.DataFrame:
        data = self.values
        columns = [column.name for column in self.columns]
        return pandas.DataFrame(data=data, columns=columns)

    def to_csv(self, separator: str = ",") -> bytes:
        return self.as_dataframe.to_csv(index=False, sep=separator).encode()

    def to_xlsx(self) -> bytes:
        bytes_buffer = io.BytesIO()
        self.as_dataframe.to_excel(bytes_buffer, index=False)
        return bytes_buffer.getvalue()

    def add_column(self, column: Column) -> None:
        self.columns.append(column)

    def add_row(self, row: List[Any]) -> None:
        if len(row) != len(self.columns):
            raise ValueError("Row does not match the number of columns")
        self.values.append(row)


@dataclass
class SampleReport:
    date: date
    name: Optional[str]
    report_data: SampleReportData
    source_key: str
    target_key: str
    owner_id: Optional[str] = None
    source_bucket: Optional[str] = None


class MarriottReportParams(TypedDict):
    source_bucket_name: str
    report_date: date
    feed_name: str
    owner_id: str
    sample_report_body: SampleReportData


class RNAReportParams(TypedDict):
    report_name: str
    report_date: date
    sample_report: SampleReportData


class BlueSkyReportConfigParams(TypedDict):
    report_name: str
    report_type: str
    source_bucket: str
    destination_database: str
    destination_schema: str
    destination_table: str
    columns: List[Dict[str, str]]


P = TypeVar("P", bound=Dict[str, Any], contravariant=True)


class ReportFactory(Protocol[P]):  # type: ignore
    def __call__(self, **kwargs: P) -> SampleReport: ...


class BlueSkyReportConfigFactory(Protocol[P]):  # type: ignore
    def __call__(self, **kwargs: P) -> BlueSkyReportConfig: ...


@pytest.fixture(autouse=True)
def patch_secrets_retriever(monkeypatch):
    monkeypatch.setattr(
        python.bluesky.sync_s3_buckets,
        "get_marriott_fdf_aws_credentials_from_env",
        lambda: {
            "AWS_ACCESS_KEY_ID": "test",
            "AWS_SECRET_ACCESS_KEY": "test",
            "AWS_DEFAULT_REGION": "test",
        },
    )


@pytest.fixture
def cli_runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def report_config_factory(
    monkeypatch, tmp_path
) -> Generator[BlueSkyReportConfigFactory[BlueSkyReportConfigParams], None, None]:  # type: ignore
    generated_report_configs: List[BlueSkyReportConfig] = []
    # patch schema directory to tmp path
    monkeypatch.setattr("python.bluesky.models.bluesky_report.REPORT_SCHEMA_DIRECTORY", tmp_path)

    def factory(
        *,
        name: str,
        type: Literal["oracle_rna", "marriott_fdf", "marriott_supplementary"],
        source_bucket: str,
        destination_database: str,
        destination_schema: str,
        destination_table: str,
        columns: List[Dict[str, str]],
    ) -> BlueSkyReportConfig:
        source = Source(
            bucket=Bucket(
                development=source_bucket, staging=source_bucket, production=source_bucket
            )
        )

        destination = Destination(
            database=Database(
                development=destination_database,
                staging=destination_database,
                production=destination_database,
            ),
            database_schema=destination_schema,
            table=destination_table,
        )

        bluesky_report_config = BlueSkyReportConfig(
            type=type,
            name=name,
            description="test report for testing",
            environment="development",
            source=source,
            destination=destination,
            columns=columns,  # type: ignore
        )
        nonlocal generated_report_configs
        generated_report_configs.append(bluesky_report_config)
        return bluesky_report_config

    yield factory  # type: ignore

    for report in generated_report_configs:
        report.report_file_path.unlink(missing_ok=True)


@pytest.fixture
def marriott_fdf_report_factory() -> ReportFactory[MarriottReportParams]:  # type: ignore
    def factory(
        *,
        source_bucket_name: str,
        report_date: date,
        feed_name: str,
        owner_id: str,
        date_format: str = "%Y%m%d",
    ) -> SampleReport:
        source_key_prefix = generate_fdf_source_prefix(
            owner_id, feed_name, report_date, date_format
        )
        source_key = f"{source_key_prefix}/{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
        target_key_prefix = generate_target_prefix(
            feed_name, report_date, MARRIOTT_FDF_DESTINATION_PREFIX
        )
        target_key = f"{target_key_prefix}/{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
        sample_report_data = SampleReportData()
        return SampleReport(
            source_bucket=source_bucket_name,
            name=feed_name,
            date=report_date,
            report_data=sample_report_data,
            owner_id=owner_id,
            source_key=source_key,
            target_key=target_key,
        )

    return factory  # type: ignore


@pytest.fixture
def marriott_supplementary_report_factory_encrypted() -> (
    ReportFactory[MarriottReportParams]  # type: ignore
):
    def factory(
        *,
        source_bucket_name: str,
        report_date: date,
        feed_name: str,
        owner_id: str,
    ) -> SampleReport:
        source_key_prefix = generate_supplementary_source_prefix(
            owner_id, report_date, date_format="%Y%m%d"
        )
        source_key = f"{source_key_prefix}/{feed_name}_{report_date.strftime('%Y%m%d')}.txt.gpg"
        target_key_prefix = generate_target_prefix(
            feed_name, report_date, MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX
        )
        target_key = f"{target_key_prefix}/{feed_name}_{report_date.strftime('%Y%m%d')}.txt"
        sample_report_data = SampleReportData()
        return SampleReport(
            source_bucket=source_bucket_name,
            name=feed_name,
            date=report_date,
            report_data=sample_report_data,
            owner_id=owner_id,
            source_key=source_key,
            target_key=target_key,
        )

    return factory  # type: ignore


@pytest.fixture
def marriott_supplementary_report_factory_not_encrypted() -> (
    ReportFactory[MarriottReportParams]  # type: ignore
):
    def factory(
        *,
        source_bucket_name: str,
        report_date: date,
        feed_name: str,
        owner_id: str,
    ) -> SampleReport:
        source_key_prefix = generate_supplementary_source_prefix(
            owner_id, report_date, date_format="%Y%m%d"
        )
        source_key = f"{source_key_prefix}/{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
        target_key_prefix = generate_target_prefix(
            feed_name, report_date, MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX
        )
        target_key = f"{target_key_prefix}/{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
        sample_report_data = SampleReportData()
        return SampleReport(
            source_bucket=source_bucket_name,
            name=feed_name,
            date=report_date,
            report_data=sample_report_data,
            owner_id=owner_id,
            source_key=source_key,
            target_key=target_key,
        )

    return factory  # type: ignore


@pytest.fixture
def rna_report_factory() -> ReportFactory[RNAReportParams]:  # type: ignore
    def factory(
        *,
        report_name: str,
        report_date: date,
    ) -> SampleReport:
        # additional report data is appended generate different S3 ETags
        sample_report_data = SampleReportData()
        sample_report_data.add_row([report_date.strftime("%Y-%m-%d"), 900, 90])
        source_key = generate_rna_source_key("test", f"{report_name}.xlsx")
        target_key = generate_destination_key(
            report_name, "xlsx", report_date, ORACLE_RNA_DESTINATION_PREFIX
        )
        return SampleReport(
            name=report_name,
            date=report_date,
            report_data=sample_report_data,
            source_key=source_key,
            target_key=target_key,
        )

    return factory  # type: ignore


@pytest.fixture
def marriott_supplementary_report_to_email_converter():
    def converter(report: SampleReport) -> email.message.EmailMessage:
        email_object = email.message.EmailMessage()
        filename = (report.name or "report").lower() + ".xlsx"
        email_object.add_attachment(
            report.report_data.to_xlsx(),
            maintype="application",
            subtype="octet-stream",
            filename=filename,
        )
        email_object["Subject"] = "Test Report"
        email_object["Body"] = "Test Report"
        email_object["From"] = "test@test.com"
        email_object["To"] = "test@data.sndr.to"
        return email_object

    return converter


@pytest.fixture(scope="session")
def moto_server():
    """Fixture to run a mocked AWS server for testing."""
    # Note: pass `port=0` to get a random free port.
    server = ThreadedMotoServer(port=0)
    server.start()
    host, port = server.get_host_and_port()
    yield f"http://{host}:{port}"
    server.stop()
    sleep(2)


@pytest.fixture()
def set_moto_server_env_vars(moto_server, monkeypatch):
    monkeypatch.setenv("AWS_ENDPOINT_URL", moto_server)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def mock_s3(moto_server, set_moto_server_env_vars):
    with mock_aws():
        mock_s3 = boto3.client("s3", endpoint_url=moto_server)
        yield mock_s3


@pytest.fixture
def gpg_key_pair():
    with tempfile.TemporaryDirectory() as temp_dir:
        gpg = gnupg.GPG(gnupghome=temp_dir)

        key_input = gpg.gen_key_input(
            key_type="RSA", key_length=2048, name_email="test@example.com", no_protection=True
        )
        key = gpg.gen_key(key_input)

        public_key = gpg.export_keys(key.fingerprint, expect_passphrase=False)
        private_key = gpg.export_keys(keyids=key.fingerprint, secret=True, expect_passphrase=False)

        yield public_key, private_key


@pytest.fixture
def encrypted_file(tmp_path, gpg_key_pair):
    public_key, _ = gpg_key_pair
    test_content = "test data content"
    encrypted_file_path = tmp_path / "test_file.txt.gpg"

    with tempfile.TemporaryDirectory() as temp_dir:
        gpg = gnupg.GPG(gnupghome=temp_dir)
        gpg.import_keys(public_key)

        encrypted_data = gpg.encrypt(
            test_content, recipients=["test@example.com"], always_trust=True
        )
        encrypted_file_path.write_bytes(str(encrypted_data).encode())

    return encrypted_file_path, test_content


# --- Live Snowflake fixtures ---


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
