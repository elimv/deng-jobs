import pytest
from datetime import datetime
from pathlib import Path
from textwrap import dedent

from python.onyx.file_meta import InboundFileMeta, OutboundFileMeta, PRFileType, RecordType

RESOURCES_DIRECTORY = Path(__file__).parent / "resources"


@pytest.fixture
def dt():
    return datetime(2011, 2, 3, 4, 5)


@pytest.fixture
def pr_file_type():
    return PRFileType()


@pytest.fixture
def pm_record_type():
    return RecordType("PM")


@pytest.fixture
def inbound_file_meta(dt, pr_file_type):
    return InboundFileMeta(file_type=pr_file_type, dt=dt)


@pytest.fixture
def outbound_file_meta(dt, pr_file_type):
    return OutboundFileMeta(file_type=pr_file_type, dt=dt)


@pytest.fixture
def pr_record():
    record_type = "PR"
    payment_record_type = "01"
    action_code = "A"
    payment_record_number = "12680010"
    brand_code = "XX"
    property_id = "ABC"
    booking_source = "OTH"
    primary_confirmation_number = "06671355"
    secondary_confirmation_number = ""
    cancelation_number = ""
    cancelation_origination_code = ""
    corporate_id_number = ""
    agency_id = "11617270"
    guest_last_name = "HOLZHAMMER"
    guest_first_name = "BRAIN"
    pnr_number = ""
    gnr_number = ""
    record_status_code = "1"
    record_reason_code = ""
    arrival_date = "20090424"
    departure_date = "20090426"
    booking_date = "20090413"
    room_type = ""
    number_of_nights = "2"
    number_of_rooms = "1"
    total_revenue = "592"
    gross_commission_due = "994"
    adjustment_amount = "255"
    net_commision_due = "91"
    commission_percentage = "100000"
    commission_flat_amount = ""
    transaction_currency_code = "USD"
    total_tax_records = "0"
    total_tax_amount = "0"
    rate_plan_code = ""
    promotion_code = ""

    raw_record_tuple = (
        record_type,
        payment_record_type,
        action_code,
        payment_record_number,
        brand_code,
        property_id,
        booking_source,
        primary_confirmation_number,
        secondary_confirmation_number,
        cancelation_number,
        cancelation_origination_code,
        corporate_id_number,
        agency_id,
        guest_last_name,
        guest_first_name,
        pnr_number,
        gnr_number,
        record_status_code,
        record_reason_code,
        arrival_date,
        departure_date,
        booking_date,
        room_type,
        number_of_nights,
        number_of_rooms,
        total_revenue,
        gross_commission_due,
        adjustment_amount,
        net_commision_due,
        commission_percentage,
        commission_flat_amount,
        transaction_currency_code,
        total_tax_records,
        total_tax_amount,
        rate_plan_code,
        promotion_code,
    )

    raw_record = "|".join(raw_record_tuple)

    return f"{raw_record}||"


@pytest.fixture
def batch_body_contents(pr_record):

    contents = (
        f"{pr_record}\n"
        "PA|12680010|XX|Agent Travel|123 Front Street|||Columbus|OH|US|12345|6141232000|USD||\n"
        "PP|12680010|XX|||||||N|Y|||||\n"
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


@pytest.fixture
def batch_file_retrieved_from_snowflake_raw():
    raw_path = RESOURCES_DIRECTORY / "raw_pr_file.csv"
    with open(raw_path) as f:
        batch_contents_with_header_body_trailer = f.read()
    return batch_contents_with_header_body_trailer


@pytest.fixture
def batch_file_retrieved_from_snowflake_augmented():
    raw_path = RESOURCES_DIRECTORY / "augmented_pr_file.csv"
    with open(raw_path) as f:
        batch_contents_with_header_body_trailer = f.read()
    return batch_contents_with_header_body_trailer


@pytest.fixture(autouse=True)
def set_environment_vars(monkeypatch):
    monkeypatch.setenv("CONFIG_ENV", "dev")
    monkeypatch.setenv("SFTP_ONYX_SECRET_NAME", "SFTP/SECRET")
    monkeypatch.setenv("SFTP_ONYX_PATH", "/SFTP_PATH")
    monkeypatch.setenv("SNOWFLAKE_SECRET_NAME", "SNOWFLAKE/SECRET")
    monkeypatch.setenv("S3_BACKUP_BUCKET_NAME", "S3_BUCKET_NAME")

    monkeypatch.setenv("DWH_DB", "DWH_DB")
    monkeypatch.setenv("PROD_REPL_DB", "PROD_REPL_DB")
    monkeypatch.setenv("S3_BUCKET", "S3_BUCKET")


@pytest.fixture(autouse=True)
def set_aws_environment_variables(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "test-token")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
