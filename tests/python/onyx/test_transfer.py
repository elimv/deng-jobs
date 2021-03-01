import pytest  # noqa
from unittest.mock import PropertyMock

from python.onyx.file_meta import InboundFileMeta
from python.onyx.transfer import FileTransfer


def test_prepare_local_batch_for_export_append_headers_and_trailer(
    tmp_path, mocker, batch_body_contents, inbound_file_meta
):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_body_contents)

    mocker.patch.object(
        InboundFileMeta, "local_file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    file_transfer = FileTransfer(file_meta=inbound_file_meta)
    file_transfer.prepare_local_batch_for_export(overwrite_header=False, overwrite_trailer=False)
    batch = file_transfer.get_batch()

    assert batch.file_has_header
    assert batch.file_has_trailer

    mocker.resetall()


def test_prepare_local_batch_for_export_avoid_overwriting_existing_header_and_footer(
    tmp_path,
    mocker,
    batch_contents_with_header_body_trailer,
    batch_header_contents,
    batch_trailer_contents,
    inbound_file_meta,
):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_contents_with_header_body_trailer)

    mocker.patch.object(
        InboundFileMeta, "local_file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    file_transfer = FileTransfer(file_meta=inbound_file_meta)
    file_transfer.prepare_local_batch_for_export(overwrite_header=False, overwrite_trailer=False)
    batch = file_transfer.get_batch()

    assert batch.get_batch_file_first_line() == batch_header_contents
    assert batch.get_batch_file_last_line() == batch_trailer_contents

    mocker.resetall()


def test_prepare_local_batch_for_export_check_file_unchanged(
    tmp_path,
    mocker,
    batch_contents_with_header_body_trailer,
    inbound_file_meta,
):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_contents_with_header_body_trailer)

    mocker.patch.object(
        InboundFileMeta, "local_file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    file_transfer = FileTransfer(file_meta=inbound_file_meta)
    file_transfer.prepare_local_batch_for_export(overwrite_header=False, overwrite_trailer=False)

    assert batch_file.read_text() == batch_contents_with_header_body_trailer

    mocker.resetall()


@pytest.mark.freeze_time("2017-05-21 20:45:32")
def test_prepare_local_batch_for_export_retrieved_and_exported_from_snowflake(
    tmp_path,
    mocker,
    inbound_file_meta,
    batch_file_retrieved_from_snowflake_raw,
    batch_file_retrieved_from_snowflake_augmented,
):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_file_retrieved_from_snowflake_raw)

    mocker.patch.object(
        InboundFileMeta, "local_file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    file_transfer = FileTransfer(file_meta=inbound_file_meta)
    file_transfer.prepare_local_batch_for_export(overwrite_header=False, overwrite_trailer=False)

    assert batch_file.read_text() == batch_file_retrieved_from_snowflake_augmented.strip("\n")

    mocker.resetall()
