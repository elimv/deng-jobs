import pytest

from python.onyx.batch import BatchHeader


@pytest.fixture
def batch_header():
    return BatchHeader(
        record_id="BH",
        batch_id="19920324001",
        origination_id="ORIGINATION_ID",
        destination_id="DESTINATION_ID",
        batch_creation_date="20110203",
        file_creation_time="0405",
        version_number="9.5",
    )


@pytest.fixture
def batch_header_text():
    header_text = "BH|ORIGINATION_ID|DESTINATION_ID|19920324001|20110203|0405|9.5|"
    return header_text


def test_get_batch_header(batch_header, batch_header_text):
    assert batch_header.get_batch_header() == batch_header_text


def test_get_batch_header_from_raw_text(batch_header, batch_header_text):
    assert BatchHeader.from_raw_text(header_string=batch_header_text) == batch_header
