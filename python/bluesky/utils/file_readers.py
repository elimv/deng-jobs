import csv
import io
import openpyxl
from dengbase.logger import logger
from pathlib import Path
from typing import Callable, List, cast

FILE_EXTENSION_HANDLERS: dict[
    str, dict[str, Callable[[bytes], List[str]] | Callable[[bytes], bool]]
] = {
    "csv": {
        "get_headers": lambda file_content: _get_csv_headers_from_bytes(
            file_content, delimiter=","
        ),
        "check_data": lambda file_content: _check_csv_has_data_from_bytes(
            file_content, delimiter=","
        ),
    },
    "txt": {
        "get_headers": lambda file_content: _get_csv_headers_from_bytes(
            file_content, delimiter="|"
        ),
        "check_data": lambda file_content: _check_csv_has_data_from_bytes(
            file_content, delimiter="|"
        ),
    },
    "xlsx": {
        "get_headers": lambda file_content: _get_excel_headers_from_bytes(file_content),
        "check_data": lambda file_content: _check_excel_has_data_from_bytes(file_content),
    },
}


def get_file_headers(file_content: bytes, file_extension: str) -> List[str]:
    """Get file headers from file content bytes."""
    file_extension = file_extension.lower().replace(".", "")

    if file_extension not in FILE_EXTENSION_HANDLERS:
        raise ValueError(f"Unsupported file extension: {file_extension}")

    return cast(List[str], FILE_EXTENSION_HANDLERS[file_extension]["get_headers"](file_content))


def check_file_has_data(file_content: bytes, file_extension: str) -> bool:
    """Check if file has data beyond headers from file content bytes."""
    file_extension = file_extension.lower().replace(".", "")

    if file_extension not in FILE_EXTENSION_HANDLERS:
        raise ValueError(f"Unsupported file extension: {file_extension}")

    return cast(bool, FILE_EXTENSION_HANDLERS[file_extension]["check_data"](file_content))


def get_supported_extensions() -> List[str]:
    """Get list of supported file extensions."""
    return [f".{ext}" for ext in FILE_EXTENSION_HANDLERS.keys()]


def _get_csv_headers_from_bytes(file_content: bytes, delimiter: str) -> List[str]:
    """Read delimited file headers from bytes."""
    text_content = file_content.decode("utf-8-sig")
    csv_file = io.StringIO(text_content)
    reader = csv.reader(csv_file, delimiter=delimiter)

    try:
        headers = next(reader)
        headers = [header.strip().upper() for header in headers]
    except StopIteration:
        headers = []

    return headers


def _check_csv_has_data_from_bytes(file_content: bytes, delimiter: str = ",") -> bool:
    """Check if delimited file has data rows beyond headers from bytes."""
    text_content = file_content.decode("utf-8-sig")
    csv_file = io.StringIO(text_content)
    reader = csv.reader(csv_file, delimiter=delimiter)

    try:
        next(reader)
        try:
            next(reader)
            return True
        except StopIteration:
            return False
    except StopIteration:
        return False


def _get_excel_headers_from_bytes(file_content: bytes) -> List[str]:
    """Read Excel headers from bytes using openpyxl."""
    excel_file = io.BytesIO(file_content)

    try:
        workbook = openpyxl.load_workbook(excel_file, read_only=True)
        worksheet = workbook.active

        headers = []
        first_row = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True), None)

        if first_row:
            headers = [str(cell).strip().upper() if cell is not None else "" for cell in first_row]
            headers = [h for h in headers if h]

        workbook.close()

    except Exception as e:
        logger.error(f"Error reading Excel file: {str(e)}")
        raise ValueError(f"Failed to read Excel file: {str(e)}")

    return headers


def _check_excel_has_data_from_bytes(file_content: bytes) -> bool:
    """Check if Excel file has data rows beyond headers from bytes using openpyxl."""
    excel_file = io.BytesIO(file_content)

    try:
        workbook = openpyxl.load_workbook(excel_file, read_only=True)
        worksheet = workbook.active

        second_row = next(worksheet.iter_rows(min_row=2, max_row=2, values_only=True), None)
        has_data = bool(
            second_row and any(cell is not None and str(cell).strip() for cell in second_row)
        )

        workbook.close()
        return has_data

    except Exception as e:
        logger.error(f"Error reading Excel file: {str(e)}")
        raise ValueError(f"Failed to read Excel file: {str(e)}")


def validate_file_extension(file_path: str, allowed_extensions: List[str]) -> bool:
    """Validate that file has an allowed extension."""
    file_extension = Path(file_path).suffix.lower()
    is_valid = file_extension in allowed_extensions

    return is_valid
