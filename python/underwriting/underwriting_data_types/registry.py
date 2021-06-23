from dengbase.logger import logger
from typing import Dict, Type

from python.underwriting.underwriting_data_types.base_underwriting_data import BaseUnderwritingData

UNDERWRITING_DATA_TYPES: Dict[str, Type[BaseUnderwritingData]] = {}


def get_underwriting_data_type_by_name(name: str) -> Type[BaseUnderwritingData]:
    try:
        underwriting_data_type = UNDERWRITING_DATA_TYPES[name]
    except KeyError as exc:
        raise ValueError(f"No underwriting data type with the name '{name}'!") from exc
    logger.info("Getting underwriting data type: %s", name)
    return underwriting_data_type


def register(name: str):
    def wrapper(cls: Type[BaseUnderwritingData]) -> Type[BaseUnderwritingData]:
        UNDERWRITING_DATA_TYPES[name] = cls
        return cls

    return wrapper


def get_all_underwriting_data_type_names():
    return sorted(UNDERWRITING_DATA_TYPES.keys())
