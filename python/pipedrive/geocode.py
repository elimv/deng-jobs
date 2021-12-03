import googlemaps
import json
import os
import pydantic
from typing import List, Optional


class AddressComponent(pydantic.BaseModel):
    long_name: str
    short_name: str
    types: List[str]


class Location(pydantic.BaseModel):
    lat: float
    lng: float


class Viewport(pydantic.BaseModel):
    northeast: Location
    southwest: Location


class Geometry(pydantic.BaseModel):
    location: Location
    location_type: str
    viewport: Viewport


class PlusCode(pydantic.BaseModel):
    compound_code: str
    global_code: str


class GoogleGeocodeResult(pydantic.BaseModel):
    address_components: List[AddressComponent]
    formatted_address: str
    geometry: Geometry
    place_id: str
    plus_code: Optional[PlusCode]
    types: List[str]

    def _get_address_component_by_type(self, address_component_type: str) -> Optional[str]:
        for address_component in self.address_components:
            if address_component_type in address_component.types:
                return address_component.long_name
        return None

    @property
    def premise(self) -> Optional[str]:
        premise = self._get_address_component_by_type("premise")
        subpremise = self._get_address_component_by_type("subpremise")
        return premise or subpremise

    @property
    def building_number(self) -> Optional[str]:
        return self._get_address_component_by_type("street_number")

    @property
    def street(self) -> Optional[str]:
        return self._get_address_component_by_type("route")

    @property
    def city(self) -> Optional[str]:
        postal_town = self._get_address_component_by_type("postal_town")
        locality = self._get_address_component_by_type("locality")
        return postal_town or locality

    @property
    def state(self) -> Optional[str]:
        return self._get_address_component_by_type("administrative_area_level_1")

    @property
    def country(self) -> Optional[str]:
        return self._get_address_component_by_type("country")

    @property
    def postal_code(self) -> Optional[str]:
        return self._get_address_component_by_type("postal_code")

    def as_json(self) -> str:
        return json.dumps(self.dict(), sort_keys=True, indent=2)


class GoogleGeocoder:
    def __init__(self, api_key: Optional[str] = None):
        if api_key is None:
            api_key = os.environ["GOOGLE_MAPS_GEOCODING_API_KEY"]
        self._client = googlemaps.Client(key=api_key)

    def geocode(self, address: str) -> GoogleGeocodeResult:
        response = self._client.geocode(address)
        return GoogleGeocodeResult(**response[0])
