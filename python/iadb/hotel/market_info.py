import json
from functools import lru_cache
from pathlib import Path
from pydantic.main import BaseModel
from typing import Dict, List

MARKET_INFORMATION_JSON_FILE = Path(__file__).parent / "market_information.json"


class MarketInformation(BaseModel):
    market: str
    aliases: List[str]
    currency_code: str


@lru_cache()
def read_market_catalog() -> Dict[str, MarketInformation]:
    with open(MARKET_INFORMATION_JSON_FILE, "r") as ff:
        data = json.load(ff)

    catalog = {}
    for market in data["markets"]:
        market_info = MarketInformation(**market)
        catalog[market_info.market] = market_info
        for alias in market_info.aliases:
            catalog[alias] = market_info

    return catalog


@lru_cache()
def get_market_info_by_name(market_name: str) -> MarketInformation:
    catalog = read_market_catalog()
    try:
        return catalog[market_name]
    except KeyError as exc:
        raise ValueError(f"No information for market '{market_name}'") from exc
