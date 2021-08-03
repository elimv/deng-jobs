import datetime
from typing import Callable, Dict, Union

from python.underwriting.errors import InvalidValueError
from python.underwriting.google_sheets import Cell, serial_number_format_to_datetime

CleanerFunctionTypes = Union[
    Callable[[Cell], str],
    Callable[[Cell], bool],
    Callable[[Cell], int],
    Callable[[Cell], float],
    Callable[[Cell], datetime.datetime],
]


def get_cleaner_function_for_field_type(field_type_name: str) -> CleanerFunctionTypes:
    cleaner_functions: Dict[str, CleanerFunctionTypes] = {
        "integer": _clean_integer_field,
        "float": _clean_float_field,
        "boolean": _clean_boolean_field,
        "date": _clean_datetime_field,
        "datetime": _clean_datetime_field,
        "text": _clean_text_field,
        "url": _clean_url_field,
    }
    try:
        cleaner = cleaner_functions[field_type_name]
    except KeyError:
        raise ValueError(f"Unrecognized data type: '{field_type_name}!")
    return cleaner


def _clean_integer_field(data: Cell) -> int:
    if not isinstance(data.value, int):
        raise InvalidValueError(f"Expected integer, got {type(data.value)}")
    return int(data.value)


def _clean_float_field(data: Cell) -> float:
    if not isinstance(data.value, (float, int)):
        raise InvalidValueError(f"Expected float, got {type(data.value)}")
    return float(data.value)


def _clean_boolean_field(data: Cell) -> bool:
    if isinstance(data.value, bool):
        value = data.value
    elif isinstance(data.value, str):
        if data.value.lower() not in ["yes", "✅", "❌", "no"]:
            raise InvalidValueError(
                f"Value cannot be converted to boolean ('{data.value}')! "
                f"Value (in lower case) must be in ['yes', '✅', '❌', 'no']."
            )
        value = data.value.lower() in ["yes", "✅"]
    else:
        raise InvalidValueError(
            f"Unexpected data type for boolean field: {type(data.value)}! "
            f"Expected `bool` or `str`"
        )
    return value


def _clean_datetime_field(data: Cell) -> datetime.datetime:
    if not isinstance(data.value, (float, int)):
        raise InvalidValueError(
            f"Can only convert floats or ints to datetimes, got {type(data.value)}",
        )
    return serial_number_format_to_datetime(float(data.value))


def _clean_text_field(data: Cell) -> str:
    if not isinstance(data.value, str):
        raise InvalidValueError(f"Unexpected data type for text field: {type(data.value)}!")
    return data.value


def _clean_url_field(data: Cell) -> str:
    if not isinstance(data.value, str):
        raise InvalidValueError(f"Unexpected data type for url field: {type(data.value)}!")
    return data.link or data.value
