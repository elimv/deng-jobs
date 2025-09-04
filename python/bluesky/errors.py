class MissingEnvironmentVariableError(Exception):
    pass


class NoFilesInMarriottBucket(Exception):
    pass


class NoEmailsForReportDate(Exception):
    pass


class IngestionException(Exception):
    pass


class FileValidationError(Exception):
    """Base class for file validation errors"""

    pass


class InvalidFileExtensionError(FileValidationError):
    """Raised when file has an unsupported extension"""

    pass


class EmptyFileError(FileValidationError):
    """Raised when file has no data beyond headers"""

    pass


class HeaderMismatchError(FileValidationError):
    """Raised when file headers don't match expected schema"""

    pass


class CsvFormatError(FileValidationError):
    """Raised when CSV/TSV/TXT file has malformed rows or inconsistent column counts"""

    pass


class CompositeValidationError(FileValidationError):
    """Raised when multiple validations fail"""

    def __init__(self, errors: list[FileValidationError]):
        self.errors = errors
        error_messages = [str(error) for error in errors]
        combined_message = "Multiple validation errors occurred:\n" + "\n".join(
            f"- {msg}" for msg in error_messages
        )
        super().__init__(combined_message)


class NoNewReportsError(Exception):
    pass
