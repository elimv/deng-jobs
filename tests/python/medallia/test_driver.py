import pandas as pd
import pytest
from pathlib import Path
from textwrap import dedent
from unittest.mock import PropertyMock

from python.medallia.driver import (
    AirbnbFileTransferMeta,
    FileTransferMeta,
    GuestFileTransferMeta,
    SonderFileTransferMeta,
)


def test_file_transfer_meta_properties(patched_file_transfer_meta):

    assert patched_file_transfer_meta.formatted_date == "201102030405"
    assert patched_file_transfer_meta.file_name == "patched_201102030405.csv"
    assert patched_file_transfer_meta.s3_backup_path == "medallia/patched_201102030405.csv"
    assert patched_file_transfer_meta.remote_file_name == "a_remote_path/patched_201102030405.csv"


def test_file_transfer_meta_get_query_path(patched_file_transfer_meta):

    expected_path = Path("python/medallia/resources/patched.sql")
    assert patched_file_transfer_meta.resource_query_path.resolve() == expected_path.resolve()


def test_file_transfer_meta_get_query_contents(patched_file_transfer_meta, tmp_path, mocker):
    query_file = tmp_path / "query.sql"
    query_file.write_text("file-contents")

    mocker.patch.object(
        FileTransferMeta, "resource_query_path", PropertyMock(return_value=query_file)
    )

    assert patched_file_transfer_meta.get_retrieval_query() == "file-contents"


def test_file_transfer_meta_get_from_file_type(dt):
    expected_guest_file_meta = GuestFileTransferMeta(dt=dt)
    expected_airbnb_file_meta = AirbnbFileTransferMeta(dt=dt)
    expected_sonder_file_meta = SonderFileTransferMeta(dt=dt)

    dynamic_guest_file_meta = FileTransferMeta.from_file_type(file_type="guest", dt=dt)
    dynamic_airbnb_file_meta = FileTransferMeta.from_file_type(file_type="airbnb", dt=dt)
    dynamic_sonder_file_meta = FileTransferMeta.from_file_type(file_type="sonder", dt=dt)

    assert dynamic_guest_file_meta.file_name == expected_guest_file_meta.file_name
    assert dynamic_airbnb_file_meta.file_name == expected_airbnb_file_meta.file_name
    assert dynamic_sonder_file_meta.file_name == expected_sonder_file_meta.file_name


def test_file_transfer_meta_get_from_file_type_does_not_exist(dt):
    with pytest.raises(ValueError):
        FileTransferMeta.from_file_type(file_type="NON-EXISTANT-FILE-TYPE", dt=dt)


def test_retrieve_from_snowflake(patched_file_transfer, tmp_path):
    mock_snowflake = patched_file_transfer.get_snowflake_hook()
    mock_snowflake.query_to_df.return_value = pd.DataFrame.from_dict(
        {"columnA": [1, 2, 3, 4, 5], "columnB": ["a", "b", "c", "d", "e"]}
    )
    local_file_path = tmp_path / "local_file_path.txt"

    patched_file_transfer.retrieve_from_snowflake(local_path=str(local_file_path))

    expected_csv = """
    columnA,columnB
    1,a
    2,b
    3,c
    4,d
    5,e
    """

    assert local_file_path.read_text() == dedent(expected_csv).lstrip()


def test_push_to_sftp(patched_file_transfer):
    sftp_hook = patched_file_transfer.get_sftp_hook()
    patched_file_transfer.push_to_sftp(local_path="local_file_path.csv")

    assert sftp_hook.copy.call_count == 1

    sftp_hook.copy.assert_called_once_with(
        confirm=True,
        create_intermediate_dirs=True,
        local_filepath="local_file_path.csv",
        remote_filepath="a_remote_path/patched_201102030405.csv",
    )


def test_push_to_s3(patched_file_transfer):
    s3_hook = patched_file_transfer.get_s3_hook()
    patched_file_transfer.push_to_s3(local_path="local_file_path.csv")

    assert s3_hook.load_file.call_count == 1

    s3_hook.load_file.assert_called_once_with(
        bucket_name="a-fake-bucket",
        filename="local_file_path.csv",
        key="medallia/patched_201102030405.csv",
        replace=True,
    )
