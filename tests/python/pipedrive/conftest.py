import json
import pathlib
import pytest

RESOURCES_DIRECTORY = pathlib.Path(__file__).parent / "resources"


@pytest.fixture
def geocode_output():
    with open(RESOURCES_DIRECTORY / "geocoder_output.json") as ff:
        geocode_result = json.load(ff)
    return geocode_result
