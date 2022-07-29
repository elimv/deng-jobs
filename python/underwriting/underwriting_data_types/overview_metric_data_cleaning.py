import datetime
from typing import TYPE_CHECKING, Any, Callable, Dict, Optional, Union

from python.underwriting.errors import InvalidValueError
from python.underwriting.google_sheets import Cell, serial_number_format_to_datetime

if TYPE_CHECKING:
    from mypy_extensions import NamedArg
else:
    NamedArg = lambda typedef, arg_name: typedef  # noqa: E731


CleanerFunctionTypes = Union[
    Callable[[Cell, NamedArg(Optional[Dict[str, Any]], "configurations")], str],  # noqa: F821
    Callable[[Cell, NamedArg(Optional[Dict[str, Any]], "configurations")], bool],  # noqa: F821
    Callable[[Cell, NamedArg(Optional[Dict[str, Any]], "configurations")], int],  # noqa: F821
    Callable[[Cell, NamedArg(Optional[Dict[str, Any]], "configurations")], float],  # noqa: F821
    Callable[
        [Cell, NamedArg(Optional[Dict[str, Any]], "configurations")],  # noqa: F821
        datetime.datetime,
    ],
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


def _clean_integer_field(data: Cell, *, configurations: Optional[Dict[str, Any]] = None) -> int:
    if not isinstance(data.value, int):
        raise InvalidValueError(f"Expected integer, got {type(data.value)}")

    return int(data.value)


def _clean_float_field(data: Cell, *, configurations: Optional[Dict[str, Any]] = None) -> float:
    if configurations is None:
        configurations = {}
    value_mapping = configurations.get("value_mapping", {})
    value = value_mapping.get(data.value, data.value)

    if not isinstance(value, (float, int)):
        raise InvalidValueError(f"Expected float, got {type(value)}")
    return float(value)


def _clean_boolean_field(data: Cell, *, configurations: Optional[Dict[str, Any]] = None) -> bool:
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


def _clean_datetime_field(
    data: Cell, *, configurations: Optional[Dict[str, Any]] = None
) -> datetime.datetime:
    if not isinstance(data.value, (float, int)):
        raise InvalidValueError(
            f"Can only convert floats or ints to datetimes, got {type(data.value)}",
        )
    return serial_number_format_to_datetime(float(data.value))


def _clean_text_field(data: Cell, *, configurations: Optional[Dict[str, Any]] = None) -> str:
    value = str(data.value)
    if not isinstance(value, str):
        raise InvalidValueError(f"Unexpected data type for text field: {type(value)}!")
    return value


def _clean_url_field(data: Cell, *, configurations: Optional[Dict[str, Any]] = None) -> str:
    if not isinstance(data.value, str):
        raise InvalidValueError(f"Unexpected data type for url field: {type(data.value)}!")
    return data.link or data.value
