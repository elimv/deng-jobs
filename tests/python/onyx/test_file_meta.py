import pytest  # noqa

from python.onyx.file_meta import (
    DetailedPaymentFileType,
    FileType,
    PMFileType,
    PRFileType,
    RejectFileType,
)
from python.onyx.utils import NoDefinedFileName


def test_inbound_file_name(inbound_file_meta):
    assert inbound_file_meta.file_name == "PRSO1102030405.in"
    assert inbound_file_meta.sftp_file_directory == "/SFTP_PATH"
    assert inbound_file_meta.formatted_date == "1102030405"
    with pytest.raises(NotImplementedError):
        inbound_file_meta.file_name_regex


def test_outbound_file_name(outbound_file_meta):
    with pytest.raises(NoDefinedFileName):
        outbound_file_meta.file_name
    assert outbound_file_meta.sftp_file_directory == "/SFTP_PATH"
    assert outbound_file_meta.file_name_regex == "^RJSO20110203[0-9]*.out$"


def test_from_file_type_raises_value_error():
    with pytest.raises(ValueError):
        FileType.from_file_type("no_file_type")


@pytest.mark.parametrize(
    "file_type_input, file_type_expected",
    [
        ("PR", PRFileType),
        ("PM", PMFileType),
        ("RJ", RejectFileType),
        ("DP", DetailedPaymentFileType),
    ],
)
def test_from_file_type(file_type_input, file_type_expected):
    file_type = FileType.from_file_type(file_type_input)
    assert file_type.FILE_TYPE == file_type_expected.FILE_TYPE
