import json
import re
import typing
from functools import lru_cache
from pathlib import Path
from pydantic import validator
from pydantic.main import BaseModel
from typing import List

MARKET_INFORMATION_JSON_FILE = Path(__file__).parent / "market_information.json"


class MarketInformation(BaseModel):
    market: str
    compset_patterns: List[typing.Pattern]
    currency_code: str

    @validator("compset_patterns", pre=True, each_item=True)
    def compile_regex_pattern(cls, pattern: str):
        compiled_re = re.compile(pattern)
        return compiled_re

    def is_compset_from_market(self, compset_name: str):
        for pattern in self.compset_patterns:
            if pattern.match(compset_name):
                return True
        return False


@lru_cache()
def read_market_catalog() -> List[MarketInformation]:
    with open(MARKET_INFORMATION_JSON_FILE, "r") as ff:
        data = json.load(ff)

    catalog = []
    for market in data["markets"]:
        catalog.append(MarketInformation(**market))
    return catalog


@lru_cache()
def get_market_info_for_compset(compset_name: str) -> MarketInformation:
    catalog = read_market_catalog()
    for market_info in catalog:
        if market_info.is_compset_from_market(compset_name):
            return market_info
    raise ValueError(f"No information for compset '{compset_name}'")
