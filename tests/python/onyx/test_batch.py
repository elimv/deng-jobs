import pytest
from unittest.mock import PropertyMock

from python.onyx.batch import Batch, BatchHeader
from python.onyx.file_meta import InboundFileMeta


def test_batch_has_headers(
    tmp_path, batch_contents_with_header_body_trailer, inbound_file_meta, mocker
):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_contents_with_header_body_trailer)

    mocker.patch.object(
        InboundFileMeta, "file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    batch = Batch(file_meta=inbound_file_meta)

    assert batch.file_has_header is True

    mocker.resetall()


def test_batch_has_no_headers(tmp_path, batch_body_contents, inbound_file_meta, mocker):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_body_contents)

    mocker.patch.object(
        InboundFileMeta, "file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    batch = Batch(file_meta=inbound_file_meta)

    assert batch.file_has_header is False

    mocker.resetall()


def test_batch_has_trailer(
    tmp_path, batch_contents_with_header_body_trailer, inbound_file_meta, mocker
):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_contents_with_header_body_trailer)

    mocker.patch.object(
        InboundFileMeta, "file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    batch = Batch(file_meta=inbound_file_meta)

    assert batch.file_has_trailer is True

    mocker.resetall()


def test_batch_has_no_trailer(tmp_path, batch_body_contents, inbound_file_meta, mocker):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_body_contents)

    mocker.patch.object(
        InboundFileMeta, "file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    batch = Batch(file_meta=inbound_file_meta)

    assert batch.file_has_trailer is False

    mocker.resetall()


def test_get_first_line(
    tmp_path,
    batch_contents_with_header_body_trailer,
    batch_header_contents,
    inbound_file_meta,
    mocker,
):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_contents_with_header_body_trailer)

    mocker.patch.object(
        InboundFileMeta, "file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    batch = Batch(file_meta=inbound_file_meta)

    assert batch.get_batch_file_first_line() == batch_header_contents

    mocker.resetall()


def test_get_last_line(
    tmp_path,
    batch_contents_with_header_body_trailer,
    batch_trailer_contents,
    inbound_file_meta,
    mocker,
):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_contents_with_header_body_trailer)

    mocker.patch.object(
        InboundFileMeta, "file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    batch = Batch(file_meta=inbound_file_meta)

    assert batch.get_batch_file_last_line() == batch_trailer_contents

    mocker.resetall()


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
