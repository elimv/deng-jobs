import os
from dengbase.logger import logger
from typing import Callable, Dict

QUERIES: Dict[str, Callable[..., str]] = {}


def get_query(query_name: str, **override_configurations: str) -> str:
    base_configurations = _get_configurations()
    try:
        query_getter = QUERIES[query_name]
    except KeyError as exc:
        raise ValueError(f"No query registered with the name '{query_name}'!") from exc
    configurations = {**base_configurations, **override_configurations}
    logger.info("Getting query '%s' with configurations: %r", query_name, configurations)
    query = query_getter(**configurations)
    return query


def _get_configurations() -> Dict[str, str]:
    configurations = {}
    if "SNOWFLAKE_DATABASE" in os.environ:
        configurations["database"] = os.environ["SNOWFLAKE_DATABASE"]
    if "AIRDNA_SCHEMA" in os.environ:
        configurations["airdna_schema"] = os.environ["AIRDNA_SCHEMA"]
    return configurations


def register_query(query_name: str):
    def wrapper(func: Callable[..., str]) -> Callable[..., str]:
        QUERIES[query_name] = func
        return func

    return wrapper
