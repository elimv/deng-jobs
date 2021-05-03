import pytest  # noqa
from unittest.mock import PropertyMock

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
