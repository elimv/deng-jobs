import logging
import pytest
from unittest.mock import PropertyMock

from python.onyx.batch import Batch, BatchHeader
from python.onyx.file_meta import InboundFileMeta


@pytest.mark.freeze_time("2017-05-21 20:45:32")
def test_generate_new_batch_header(inbound_file_meta):
    batch = Batch(file_meta=inbound_file_meta)
    headers = batch.generate_new_batch_header()
    expected_headers = BatchHeader(
        batch_id="110203001",
        batch_creation_date="20170521",
        file_creation_time="2045",
        origination_id="SO",
        destination_id="HCC",
        version_number="9.5",
    )

    assert headers == expected_headers


def test_retrieve_records_from_file(
    tmp_path,
    mocker,
    inbound_file_meta,
    batch_contents_with_header_body_trailer,
    batch_trailer_contents,
    batch_header_contents,
    caplog,
):

    caplog.set_level(logging.INFO)

    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_contents_with_header_body_trailer)

    mocker.patch.object(
        InboundFileMeta, "file_name", PropertyMock(return_value=batch_file.as_posix())
    )
    batch = Batch(file_meta=inbound_file_meta)

    batch.retrieve_records_from_file()

    assert len(batch.records["PR"]) == 1
    assert len(batch.records["PP"]) == 1
    assert len(batch.records["PA"]) == 1

    assert batch_trailer_contents in caplog.text
    assert batch_header_contents in caplog.text
