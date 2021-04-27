import pytest  # noqa

from python.onyx.file_meta import FileMeta


def test_inbound_file_name(inbound_file_meta):
    assert inbound_file_meta.file_name == "PRSO1102030405.in"
    assert inbound_file_meta.local_file_path == "PRSO1102030405.in"
    assert inbound_file_meta.sftp_file_path == "/SFTP_PATH/PRSO1102030405.in"


def test_outbound_file_name(outbound_file_meta):
    assert outbound_file_meta.file_name == "PR20110203000.out"
    assert outbound_file_meta.local_file_path == "PR20110203000.out"
    assert outbound_file_meta.sftp_file_path == "/SFTP_PATH/PR20110203000.out"
