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
