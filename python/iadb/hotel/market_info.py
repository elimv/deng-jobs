import json
from functools import lru_cache
from pathlib import Path
from pydantic.main import BaseModel
from typing import List

MARKET_INFORMATION_JSON_FILE = Path(__file__).parent / "market_information.json"


class MarketInformation(BaseModel):
    smith_travel_research_name: str
    city: str
    currency_code: str


class MarketCatalog(BaseModel):
    markets: List[MarketInformation]


@lru_cache()
def read_market_catalog() -> MarketCatalog:
    with open(MARKET_INFORMATION_JSON_FILE, "r") as ff:
        data = json.load(ff)
    catalog = MarketCatalog(**data)
    return catalog


@lru_cache()
def get_market_info_by_name(market_name: str) -> MarketInformation:
    catalog = read_market_catalog()
    for market in catalog.markets:
        if market.smith_travel_research_name == market_name:
            return market
    else:
        raise ValueError(f"No information for market '{market_name}'")
