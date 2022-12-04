import pytest  # noqa
from pathlib import Path
from unittest.mock import Mock, PropertyMock

from python.onyx.batch import Batch
from python.onyx.file_meta import InboundFileMeta
from python.onyx.transfer import FileTransfer


@pytest.mark.freeze_time("2017-05-21 20:45:32")
def test_write_csv_from_snowflake(
    mocker,
    monkeypatch,
    tmp_path,
    inbound_file_meta,
    pr_record,
):
    batch_file = tmp_path / "batch_file.txt"
    mocker.patch.object(
        InboundFileMeta, "file_name", PropertyMock(return_value=batch_file.as_posix())
    )

    batch = Batch(file_meta=inbound_file_meta)

    def mock_get_batch(self=None):
        return batch

    def mock_retrieve_records_from_snowflake(self=None, session=None):
        batch.records["PR"] = [pr_record]

    monkeypatch.setattr(FileTransfer, "get_batch", mock_get_batch)
    monkeypatch.setattr(
        batch, "retrieve_records_from_snowflake", mock_retrieve_records_from_snowflake
    )

    transfer = FileTransfer(file_meta=inbound_file_meta)
    transfer.write_csv_file_from_snowflake()

    expected_file_contents = (
        "BH|SO|HCC|110203001|20170521|2045|9.5|\n"
        "PR|01|A|12680010|XX|ABC|OTH|06671355"
        "|||||11617270|HOLZHAMMER|BRAIN||||1||20090424|20090426|20090413||2|1"
        "|592|994|255|91|100000||USD|0|0||||\n"
        "BT|1|0|0|0|0|0|0|0|0|0|0|0|0|0|0|0|0|592|994|255|91|0|0|0|0|0|0|0|"
    )
    assert batch_file.read_text() == expected_file_contents


def test_write_snowflake_table_from_csv_file(
    mocker,
    outbound_file_transfer,
    reject_record_in_file,
    batch_header_contents,
    batch_trailer_contents,
    reject_record,
    mocked_session,
):
    mocked_batch_file = Mock()
    mocked_batch_file.__iter__ = Mock(
        return_value=iter([batch_header_contents, reject_record_in_file, batch_trailer_contents])
    )
    mocker.patch("python.onyx.batch.FileReaderContainer", return_value=mocked_batch_file)

    outbound_file_transfer.write_snowflake_table_from_csv_file("testfile")
    assert mocked_session.add_all.called
    args, kwargs = mocked_session.add_all.call_args
    record_list_passed = args[0]
    assert len(record_list_passed) == 1
    assert record_list_passed[0].payment_record_number == reject_record.payment_record_number


@pytest.mark.parametrize(
    "dir_contents,result",
    [(["RJSO20110203000.out", "PR20110203000.in"], True), (["file1", "file2"], False)],
)
def test_exists_file_sftp(mocker, outbound_file_meta, dir_contents, result):
    file_transfer_test = FileTransfer(outbound_file_meta)
    mocked_sftp_hook = Mock()
    mocked_sftp_hook.list_dir.return_value = dir_contents
    mocker.patch("python.onyx.transfer.get_sftp_hook_from_secret", return_value=mocked_sftp_hook)
    assert file_transfer_test.exists_file_sftp() == result


@pytest.mark.parametrize(
    "dir_contents,result",
    [
        (["RJSO20110203000.out", "PR20110203000.in"], ["RJSO20110203000.out"]),
        (["file1", "file2"], []),
    ],
)
def test_get_matching_files_sftp(mocker, outbound_file_meta, dir_contents, result):
    file_transfer_test = FileTransfer(outbound_file_meta)
    mocked_sftp_hook = Mock()
    mocked_sftp_hook.list_dir.return_value = dir_contents
    mocker.patch("python.onyx.transfer.get_sftp_hook_from_secret", return_value=mocked_sftp_hook)
    assert file_transfer_test.get_matching_files_sftp() == result


def test_pull_from_sftp(mock_sftp_hook, outbound_file_transfer):
    outbound_file_transfer.pull_from_sftp(filename="testfile")
    assert mock_sftp_hook.copy.called
    args, kwargs = mock_sftp_hook.copy.call_args
    assert kwargs["local_filepath"] == Path("testfile")
    assert kwargs["remote_filepath"] == "/SFTP_PATH/testfile"


def test_push_to_sftp(mock_sftp_hook, inbound_file_transfer):
    inbound_file_transfer.push_to_sftp()
    assert mock_sftp_hook.copy.called
    args, kwargs = mock_sftp_hook.copy.call_args
    assert kwargs["local_filepath"] == "PRSO1102030405.in"
    assert kwargs["remote_filepath"] == "/SFTP_PATH/PRSO1102030405.in"
    assert kwargs["create_intermediate_dirs"]
    assert kwargs["confirm"]


def test_push_to_s3(mocker, outbound_file_transfer):
    mock_s3_hook = Mock()
    mock_s3_hook.check_for_key.return_value = True
    mocker.patch("python.onyx.transfer.S3Hook", return_value=mock_s3_hook)
    with pytest.raises(ValueError):
        outbound_file_transfer.push_to_s3(filename="testfile")
    outbound_file_transfer.push_to_s3(force=True, filename="testfile")
    args, kwargs = mock_s3_hook.load_file.call_args
    assert kwargs["filename"] == "testfile"
    assert kwargs["key"] == "/SFTP_PATH/testfile"
