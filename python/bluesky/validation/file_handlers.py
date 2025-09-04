import csv
import io
import openpyxl
from abc import ABC, abstractmethod
from dengbase.logger import logger
from pathlib import Path
from typing import List

from python.bluesky.errors import CsvFormatError


class BaseFileHandler(ABC):
    def __init__(self, file_content: bytes, file_path: str):
        self.file_content = file_content
        self.file_path = file_path

    @abstractmethod
    def get_headers(self) -> List[str]:
        pass

    @abstractmethod
    def has_data(self) -> bool:
        pass

    @abstractmethod
    def validate_format(self) -> None:
        pass


class CsvFileHandler(BaseFileHandler):
    def __init__(self, file_content: bytes, file_path: str):
        super().__init__(file_content, file_path)
        file_extension = Path(file_path).suffix.lower().replace(".", "")
        delimiter_map = {"csv": ",", "txt": "|"}
        self.delimiter = delimiter_map[file_extension]

    def get_headers(self) -> List[str]:
        text_content = self.file_content.decode("utf-8-sig")
        csv_file = io.StringIO(text_content)
        reader = csv.reader(csv_file, delimiter=self.delimiter)

        try:
            headers = next(reader)
            headers = [header.strip().upper() for header in headers]
        except StopIteration:
            headers = []

        return headers

    def has_data(self) -> bool:
        text_content = self.file_content.decode("utf-8-sig")
        csv_file = io.StringIO(text_content)
        reader = csv.reader(csv_file, delimiter=self.delimiter)

        try:
            next(reader)
            try:
                next(reader)
                return True
            except StopIteration:
                return False
        except StopIteration:
            return False

    def validate_format(self) -> None:
        try:
            text_content = self.file_content.decode("utf-8-sig")
            csv_file = io.StringIO(text_content)
            reader = csv.reader(csv_file, delimiter=self.delimiter)

            header_row = None
            expected_column_count = None
            malformed_rows = []  # type: ignore

            for row_number, row in enumerate(reader, 1):
                if not any(cell.strip() for cell in row if cell is not None):
                    continue

                if header_row is None:
                    header_row = row
                    expected_column_count = len(row)
                    continue

                current_column_count = len(row)
                if current_column_count != expected_column_count:
                    malformed_rows.append(
                        {
                            "row_number": row_number,
                            "expected_columns": expected_column_count,
                            "actual_columns": current_column_count,
                        }
                    )

            if malformed_rows:
                error_details = []
                for row_info in malformed_rows:
                    error_details.append(
                        f"Row {row_info['row_number']}: expected {row_info['expected_columns']} "
                        f"columns but found {row_info['actual_columns']}"
                    )

                error_msg = (
                    f"CSV format validation failed for {self.file_path}. "
                    f"Found {len(malformed_rows)} malformed rows:\n" + "\n".join(error_details)
                )
                logger.error(error_msg)
                raise CsvFormatError(error_msg)

        except UnicodeDecodeError as e:
            error_msg = f"Failed to decode file {self.file_path} as UTF-8: {str(e)}"
            logger.error(error_msg)
            raise CsvFormatError(error_msg)
        except Exception as e:
            if isinstance(e, CsvFormatError):
                raise
            error_msg = f"Failed to validate CSV format for {self.file_path}: {str(e)}"
            logger.error(error_msg)
            raise CsvFormatError(error_msg)


class ExcelFileHandler(BaseFileHandler):
    def get_headers(self) -> List[str]:
        excel_file = io.BytesIO(self.file_content)

        try:
            workbook = openpyxl.load_workbook(excel_file, read_only=True)
            worksheet = workbook.active

            headers = []
            first_row = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True), None)

            if first_row:
                headers = [
                    str(cell).strip().upper() if cell is not None else "" for cell in first_row
                ]
                headers = [h for h in headers if h]

            workbook.close()

        except Exception as e:
            logger.error(f"Error reading Excel file: {str(e)}")
            raise ValueError(f"Failed to read Excel file: {str(e)}")

        return headers

    def has_data(self) -> bool:
        excel_file = io.BytesIO(self.file_content)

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

    def validate_format(self) -> None:
        pass


def create_file_handler(file_path: str, file_content: bytes) -> BaseFileHandler:
    file_extension = Path(file_path).suffix.lower().replace(".", "")

    if file_extension in ["csv", "txt"]:
        return CsvFileHandler(file_content, file_path)
    elif file_extension == "xlsx":
        return ExcelFileHandler(file_content, file_path)
    else:
        raise ValueError(f"Unsupported file extension: {file_extension}")


def get_supported_extensions() -> List[str]:
    return [".csv", ".txt", ".xlsx"]
