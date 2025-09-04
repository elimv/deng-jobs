import io
import pytest
from openpyxl import Workbook
from unittest.mock import Mock

from python.bluesky.errors import (
    CompositeValidationError,
    CsvFormatError,
    EmptyFileError,
    HeaderMismatchError,
    InvalidFileExtensionError,
)
from python.bluesky.validation.file_handlers import CsvFileHandler, create_file_handler
from python.bluesky.validation.pre_ingestion_validations import (
    validate_column_headers_match,
    validate_file_extension_allowed,
    validate_file_format,
    validate_file_not_empty,
)


@pytest.mark.parametrize("wrong_extension", [".tsv", ".doc", ""])
def test_invalid_file_extension_raises_error(wrong_extension):
    with pytest.raises(
        InvalidFileExtensionError, match=f"File extension '{wrong_extension}' is not allowed"
    ):
        validate_file_extension_allowed(f"test_file.{wrong_extension}")


def test_file_with_only_headers_raises_error():
    csv_content = b"header1,header2"
    with pytest.raises(EmptyFileError, match="File has headers but no data rows"):
        validate_file_not_empty(csv_content, "test.csv")


def test_xlsx_file_with_only_headers_raises_error():
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["header1", "header2"])
    xlsx_content = io.BytesIO()
    workbook.save(xlsx_content)
    xlsx_content_bytes = xlsx_content.getvalue()

    with pytest.raises(EmptyFileError, match="File has headers but no data rows"):
        validate_file_not_empty(xlsx_content_bytes, "test.xlsx")


def test_file_parsing_error_raises_empty_file_error():
    invalid_content = b"\x00\x01\x02\xff"
    with pytest.raises(EmptyFileError, match="Failed to validate file content"):
        validate_file_not_empty(invalid_content, "test.csv")


@pytest.fixture
def mock_report_config():
    config = Mock()
    column1 = Mock()
    column1.name = "column1"
    column2 = Mock()
    column2.name = "column2"
    config.columns = [column1, column2]
    return config


def test_mixed_missing_and_unexpected_columns_raises_error(mock_report_config):
    csv_content = b"column1,extra_column\nvalue1,value2"
    with pytest.raises(HeaderMismatchError) as exc_info:
        validate_column_headers_match(csv_content, "test.csv", mock_report_config)

    error_msg = str(exc_info.value)
    assert "Missing columns: ['COLUMN2']" in error_msg
    assert "Unexpected columns: ['EXTRA_COLUMN']" in error_msg


@pytest.fixture
def validation_test_cases():
    # Create xlsx content with headers and data
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["column1", "column2"])
    worksheet.append(["value1", "value2"])
    worksheet.append(["value3", "value4"])
    xlsx_content = io.BytesIO()
    workbook.save(xlsx_content)
    xlsx_content.seek(0)

    return [
        {
            "file_extension": ".csv",
            "file_content": b"column1,column2\nvalue1,value2\nvalue3,value4",
            "description": "CSV file with valid headers and data",
        },
        {
            "file_extension": ".xlsx",
            "file_content": xlsx_content.getvalue(),
            "description": "XLSX file with valid headers and data",
        },
    ]


def test_comprehensive_validation_success(validation_test_cases, mock_report_config):
    for test_case in validation_test_cases:
        file_path = f"test_file{test_case['file_extension']}"

        validate_file_extension_allowed(file_path)
        validate_file_not_empty(test_case["file_content"], file_path)

        # Only call format validation for CSV/TXT files
        if test_case["file_extension"] in [".csv", ".txt"]:
            handler = create_file_handler(file_path, test_case["file_content"])
            handler.validate_format()

        validate_column_headers_match(test_case["file_content"], file_path, mock_report_config)


def test_composite_validation_error():
    error1 = InvalidFileExtensionError("Invalid extension")
    error2 = EmptyFileError("File is empty")
    error3 = HeaderMismatchError("Headers don't match")

    composite_error = CompositeValidationError([error1, error2, error3])

    assert len(composite_error.errors) == 3
    assert composite_error.errors[0] == error1
    assert composite_error.errors[1] == error2
    assert composite_error.errors[2] == error3

    error_message = str(composite_error)
    assert "Multiple validation errors occurred:" in error_message
    assert "- Invalid extension" in error_message
    assert "- File is empty" in error_message
    assert "- Headers don't match" in error_message


def test_csv_file_handler_valid_csv_passes():
    csv_content = b"column1,column2,column3\nvalue1,value2,value3\nvalue4,value5,value6"
    handler = CsvFileHandler(csv_content, "test.csv")
    handler.validate_format()


def test_csv_file_handler_valid_txt_passes():
    txt_content = b"column1|column2|column3\nvalue1|value2|value3\nvalue4|value5|value6"
    handler = CsvFileHandler(txt_content, "test.txt")
    handler.validate_format()


def test_create_file_handler_unsupported_extension_raises_error():
    xlsx_content = b"dummy content"
    with pytest.raises(ValueError, match="Unsupported file extension"):
        create_file_handler("test.doc", xlsx_content)


def test_csv_file_handler_with_extra_comma_raises_error():
    csv_content = b"column1,column2,column3\nvalue1,value2,value3\nvalue4,value5,value6,extra"
    handler = CsvFileHandler(csv_content, "test.csv")

    with pytest.raises(CsvFormatError) as exc_info:
        handler.validate_format()

    error_msg = str(exc_info.value)
    assert "Row 3: expected 3 columns but found 4" in error_msg
    assert "CSV format validation failed" in error_msg


def test_csv_file_handler_with_missing_column_raises_error():
    csv_content = b"column1,column2,column3\nvalue1,value2,value3\nvalue4,value5"
    handler = CsvFileHandler(csv_content, "test.csv")

    with pytest.raises(CsvFormatError) as exc_info:
        handler.validate_format()

    error_msg = str(exc_info.value)
    assert "Row 3: expected 3 columns but found 2" in error_msg


def test_txt_file_handler_with_wrong_delimiter_raises_error():
    txt_content = b"column1|column2|column3\nvalue1,value2,value3"
    handler = CsvFileHandler(txt_content, "test.txt")

    with pytest.raises(CsvFormatError) as exc_info:
        handler.validate_format()

    error_msg = str(exc_info.value)
    assert "Row 2: expected 3 columns but found 1" in error_msg


def test_csv_file_handler_empty_rows_are_skipped():
    csv_content = b"column1,column2,column3\nvalue1,value2,value3\n\n\nvalue4,value5,value6"
    handler = CsvFileHandler(csv_content, "test.csv")
    handler.validate_format()


def test_csv_file_handler_multiple_malformed_rows():
    csv_content = b"column1,column2,column3\nvalue1,value2,value3,extra\nvalue4,value5\nvalue6,value7,value8,extra1,extra2"  # noqa: E501
    handler = CsvFileHandler(csv_content, "test.csv")

    with pytest.raises(CsvFormatError) as exc_info:
        handler.validate_format()

    error_msg = str(exc_info.value)
    assert "Found 3 malformed rows" in error_msg
    assert "Row 2: expected 3 columns but found 4" in error_msg
    assert "Row 3: expected 3 columns but found 2" in error_msg
    assert "Row 4: expected 3 columns but found 5" in error_msg


def test_csv_file_handler_reports_all_malformed_rows():
    header = b"column1,column2,column3\n"
    malformed_rows = b"".join([b"value,extra\n" for _ in range(5)])
    csv_content = header + malformed_rows
    handler = CsvFileHandler(csv_content, "test.csv")

    with pytest.raises(CsvFormatError) as exc_info:
        handler.validate_format()

    error_msg = str(exc_info.value)
    assert "Found 5 malformed rows:" in error_msg


def test_csv_file_handler_invalid_utf8_raises_error():
    invalid_content = b"\xff\xfe\x00invalid"
    handler = CsvFileHandler(invalid_content, "test.csv")

    with pytest.raises(CsvFormatError, match="Failed to decode file.*as UTF-8"):
        handler.validate_format()


def test_csv_file_handler_with_quoted_commas_passes():
    csv_content = (
        b'column1,column2,column3\nvalue1,"value,with,commas",value3\nvalue4,value5,value6'
    )
    handler = CsvFileHandler(csv_content, "test.csv")
    handler.validate_format()


def test_validate_file_format_csv_passes():
    csv_content = b"column1,column2,column3\nvalue1,value2,value3\nvalue4,value5,value6"
    validate_file_format(csv_content, "test.csv")


def test_validate_file_format_txt_passes():
    txt_content = b"column1|column2|column3\nvalue1|value2|value3\nvalue4|value5|value6"
    validate_file_format(txt_content, "test.txt")


def test_validate_file_format_csv_with_extra_comma_raises_error():
    csv_content = b"column1,column2,column3\nvalue1,value2,value3\nvalue4,value5,value6,extra"
    with pytest.raises(CsvFormatError):
        validate_file_format(csv_content, "test.csv")


def test_validate_file_format_skips_xlsx_files():
    xlsx_content = b"dummy content"
    validate_file_format(xlsx_content, "test.xlsx")


def test_validate_file_format_skips_doc_files():
    doc_content = b"dummy content"
    validate_file_format(doc_content, "test.doc")
