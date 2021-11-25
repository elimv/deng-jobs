import responses

from python.pipedrive.geocode import GoogleGeocoder, GoogleGeocodeResult


def test_google_geocoder_returns_google_geocode_result_object(
    monkeypatch, geocode_output, mocked_responses
):
    address = "123 street, city, state, country"

    googlemaps_api_key_prefix = "AIza"
    api_key = f"{googlemaps_api_key_prefix} api_key"
    monkeypatch.setenv("GOOGLE_MAPS_GEOCODING_API_KEY", api_key)

    url = f"https://maps.googleapis.com/maps/api/geocode/json?address={address}&key={api_key}"
    formatted_url = url.replace(" ", "+").replace(",", "%2C")
    mocked_responses.add(responses.GET, formatted_url, json=geocode_output, status=200)

    google_geocoder = GoogleGeocoder()
    google_geocode_result = google_geocoder.geocode(address)

    assert isinstance(google_geocode_result, GoogleGeocodeResult)


def test_google_geocode_result_object_can_be_created_from_json(geocode_output):
    result = geocode_output["results"][0]
    google_geocode_result = GoogleGeocodeResult(**result)
    assert isinstance(google_geocode_result, GoogleGeocodeResult)
