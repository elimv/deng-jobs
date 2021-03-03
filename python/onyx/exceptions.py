class InvalidRecordException(Exception):
    pass


class InvalidHeaderException(InvalidRecordException):
    pass


class InvalidTrailerException(InvalidRecordException):
    pass
