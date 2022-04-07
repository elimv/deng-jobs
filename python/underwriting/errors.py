from typing import Any


class UnderwritingSheetIsMissingTab(Exception):
    def __init__(self, msg: str, tab_name: str):
        super().__init__(msg)
        self.tab_name = tab_name


class DataCellCleaningError(Exception):
    def __init__(self, msg: str, field: str, value: Any):
        super().__init__(msg)
        self.field = field
        self.value = value


class DataValidationError(Exception):
    pass


class InvalidValueError(Exception):
    pass
