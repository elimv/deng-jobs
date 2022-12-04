import pytest
from datetime import datetime
from textwrap import dedent
from unittest.mock import Mock

from python.onyx import db
from python.onyx.file_meta import InboundFileMeta, OutboundFileMeta, PRFileType, RejectFileType
from python.onyx.record_type import PaymentRecordRecordType, RejectRecordType
from python.onyx.transfer import FileTransfer


@pytest.fixture
def dt():
    return datetime(2011, 2, 3, 4, 5)


@pytest.fixture
def pr_file_type():
    return PRFileType()


@pytest.fixture
def reject_file_type():
    return RejectFileType()


@pytest.fixture
def inbound_file_meta(dt, pr_file_type):
    return InboundFileMeta(file_type=pr_file_type, dt=dt)


@pytest.fixture
def inbound_file_transfer(inbound_file_meta):
    return FileTransfer(inbound_file_meta)


@pytest.fixture
def outbound_file_meta(dt, reject_file_type):
    return OutboundFileMeta(file_type=reject_file_type, dt=dt)


@pytest.fixture
def outbound_file_transfer(outbound_file_meta):
    return FileTransfer(outbound_file_meta)


@pytest.fixture
def pr_record():
    return PaymentRecordRecordType(
        record_type="PR",
        payment_record_type="01",
        action_code="A",
        payment_record_number="12680010",
        brand_code="XX",
        property_id="ABC",
        booking_source="OTH",
        primary_confirmation_number="06671355",
        secondary_confirmation_number=None,
        cancellation_number=None,
        cancellation_origination_code=None,
        corporate_id_number=None,
        agency_id="11617270",
        guest_last_name="HOLZHAMMER",
        guest_first_name="BRAIN",
        pnr_number=None,
        gnr_number=None,
        record_status_code="1",
        record_reason_code=None,
        arrival_date="20090424",
        departure_date="20090426",
        booking_date="20090413",
        room_type=None,
        number_of_nights="2",
        number_of_rooms="1",
        total_revenue="592",
        gross_commission_due="994",
        adjustment_amount="255",
        net_commission_due="91",
        commission_percentage="100000",
        commission_flat_amount=None,
        transaction_currency_code="USD",
        total_tax_records="0",
        total_tax_amount="0",
        rate_plan_code=None,
        promotion_code=None,
    )


@pytest.fixture
def reject_record():
    return RejectRecordType(
        record_type="RJ",
        brand_code="SO",
        payment_record_number="000002873641",
        property_id="16856",
        record_type_flag="PA",
        error_code="64706765",
        snapshot_date="2011-02-03",
    )


@pytest.fixture
def pr_record_string():
    record_string = (
        "PR|01|A|12680010|XX|ABC|OTH|06671355|||||11617270|HOLZHAMMER|BRAIN||||1||20090424|"
        "20090426|20090413||2|1|592|994|255|91|100000||USD|0|0||||"
    )
    return record_string


@pytest.fixture
def reject_record_string():
    record_string = "RJ|SO|000002873641|16856|PA|64706765||"
    return record_string


@pytest.fixture
def reject_record_in_file(reject_record_string):
    return reject_record_string + "\n"


@pytest.fixture
def batch_body_contents(pr_record_string):
    contents = (
        f"{pr_record_string}\n"
        "PA|12680010|XX|Agent Travel|123 Front Street|||Columbus|OH|US|12345|6141232000|USD||\n"
        "PP|12680010|XX|||||||N|Y||||\n"
    )
    contents = dedent(contents)
    return contents


@pytest.fixture
def batch_header_contents():
    return "BH|XX|HCC|20090507001|20090507|1559|9.5|\n"


@pytest.fixture
def batch_trailer_contents():
    return "BT|608|000|0|0|0|0|0|0|0|0|0|0|0|0|0|0|0|5750023|574517|0|574517|0|0|608|608|0|0|0|\n"


@pytest.fixture
def batch_contents_with_header_body_trailer(
    batch_header_contents, batch_body_contents, batch_trailer_contents
):
    return batch_header_contents + batch_body_contents + batch_trailer_contents


@pytest.fixture(autouse=True)
def set_environment_vars(monkeypatch):
    monkeypatch.setenv("CONFIG_ENV", "dev")
    monkeypatch.setenv("SFTP_ONYX_SECRET_NAME", "SFTP/SECRET")
    monkeypatch.setenv("SFTP_ONYX_INBOUND_PATH", "/SFTP_PATH")
    monkeypatch.setenv("SFTP_ONYX_OUTBOUND_PATH", "/SFTP_PATH")
    monkeypatch.setenv("SNOWFLAKE_SECRET_NAME", "SNOWFLAKE/SECRET")
    monkeypatch.setenv("S3_BACKUP_BUCKET_NAME", "S3_BUCKET_NAME")
    monkeypatch.setenv("SLACK_CHANNEL_NAME", "#slack-channel-name")
    monkeypatch.setenv("SLACK_SECRET_NAME", "SLACK/SECRET")

    monkeypatch.setenv("DWH_DB", "DWH_DB")
    monkeypatch.setenv("PROD_REPL_DB", "PROD_REPL_DB")
    monkeypatch.setenv("S3_BUCKET", "S3_BUCKET")


@pytest.fixture(autouse=True)
def set_aws_environment_variables(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture(autouse=True)
def mocked_session(mocker):
    mocked_session = mocker.patch.object(db, "Session")
    return mocked_session


@pytest.fixture(autouse=True)
def mocked_engine(mocker):
    mocked_engine = mocker.patch.object(db, "engine")
    return mocked_engine


@pytest.fixture
def mock_sftp_hook(mocker):
    mock_sftp_hook = Mock()
    sftp = Mock()
    mock_sftp_hook.ssh_hook.get_conn().open_sftp().__enter__ = sftp
    mock_sftp_hook.ssh_hook.get_conn().open_sftp().__exit__ = Mock()
    sftp.stat.return_value = True
    mocker.patch("python.onyx.transfer.get_sftp_hook_from_secret", return_value=mock_sftp_hook)
    return mock_sftp_hook
