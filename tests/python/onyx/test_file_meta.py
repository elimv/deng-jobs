import pytest  # noqa
from pathlib import Path

from python.onyx.file_meta import FileMeta


def test_inbound_file_name(inbound_file_meta):
    assert inbound_file_meta.file_name == "PRSO1102030405.in"
    assert inbound_file_meta.local_file_path == "PRSO1102030405.in"
    assert inbound_file_meta.sftp_file_path == "/SFTP_PATH/PRSO1102030405.in"


def test_outbound_file_name(outbound_file_meta):
    assert outbound_file_meta.file_name == "PRHCC1102030405.in"
    assert outbound_file_meta.local_file_path == "PRHCC1102030405.in"
    assert outbound_file_meta.sftp_file_path == "/SFTP_PATH/PRHCC1102030405.in"


def test_infer_from_file_name_outbound(outbound_file_meta, pr_file_type):
    file_name = "PRHCC1102030405.in"
    inferred_file_meta = FileMeta.infer_from_file_name(file_name=file_name)

    assert inferred_file_meta.local_file_path == outbound_file_meta.local_file_path
    assert inferred_file_meta.sftp_file_path == outbound_file_meta.sftp_file_path
    assert inferred_file_meta.dt == outbound_file_meta.dt
    assert inferred_file_meta.file_type.FILE_TYPE == pr_file_type.FILE_TYPE


def test_infer_from_file_name_inbound(inbound_file_meta, pr_file_type):
    file_name = "PRSO1102030405.in"
    inferred_file_meta = FileMeta.infer_from_file_name(file_name=file_name)

    assert inferred_file_meta.local_file_path == inbound_file_meta.local_file_path
    assert inferred_file_meta.sftp_file_path == inbound_file_meta.sftp_file_path
    assert inferred_file_meta.dt == inbound_file_meta.dt
    assert inferred_file_meta.file_type.FILE_TYPE == pr_file_type.FILE_TYPE


def test_retrival_query_path(pm_record_type):
    expected_path = Path("python/onyx/queries/PM_retrival_query.sql")
    assert pm_record_type.retrival_query_path.resolve() == expected_path.resolve()
