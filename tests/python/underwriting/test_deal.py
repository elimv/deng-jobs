import datetime
import pytest

from python.underwriting.load_data_from_underwriting_sheets import should_be_updated


@pytest.mark.parametrize("days_since_previous_update", [1, 0, -1])
def test_deal_should_always_be_updated_if_sheet_url_has_changed(days_since_previous_update):
    sheet_updated_datetime = datetime.datetime(2021, 8, 7, 12, 0, 0)
    current_sheet_id = "current-sheet-id"
    current_sheet_url = f"https://docs.google.com/spreadsheets/d/{current_sheet_id}"
    previous_sheet_id = "previous-sheet-id"
    previous_sheet_url = f"https://docs.google.com/spreadsheets/d/{previous_sheet_id}"

    previous_update = sheet_updated_datetime + datetime.timedelta(days=-days_since_previous_update)
    previous_extract = previous_update + datetime.timedelta(hours=1)

    deal_info = {
        "deal_id": 100,
        "link_to_underwriting": current_sheet_url,
        "most_recent_underwriting_sheet_url": previous_sheet_url,
        "most_recent_sheet_updated_datetime": previous_update,
        "most_recent_sheet_extraction_datetime": previous_extract,
    }
    drive_modification_times = {current_sheet_id: sheet_updated_datetime}

    assert should_be_updated(deal_info, drive_modification_times) is True


def test_deal_should_be_updated_if_sheet_has_been_updated_since_last_extraction():
    sheet_updated_datetime = datetime.datetime(2021, 8, 7, 12, 0, 0)
    current_sheet_id = "current-sheet-id"
    current_sheet_url = f"https://docs.google.com/spreadsheets/d/{current_sheet_id}"

    previous_update = sheet_updated_datetime + datetime.timedelta(days=-1)
    previous_extract = previous_update + datetime.timedelta(hours=1)

    deal_info = {
        "deal_id": 100,
        "link_to_underwriting": current_sheet_url,
        "most_recent_underwriting_sheet_url": current_sheet_url,
        "most_recent_sheet_updated_datetime": previous_update,
        "most_recent_sheet_extraction_datetime": previous_extract,
    }
    drive_modification_times = {current_sheet_id: sheet_updated_datetime}

    assert should_be_updated(deal_info, drive_modification_times) is True


def test_deal_should_not_be_updated_if_sheet_has_not_been_updated_since_last_extraction():
    sheet_updated_datetime = datetime.datetime(2021, 8, 7, 12, 0, 0)
    current_sheet_id = "current-sheet-id"
    current_sheet_url = f"https://docs.google.com/spreadsheets/d/{current_sheet_id}"

    previous_update = sheet_updated_datetime
    previous_extract = previous_update + datetime.timedelta(hours=1)
    deal_info = {
        "deal_id": 100,
        "link_to_underwriting": current_sheet_url,
        "most_recent_underwriting_sheet_url": current_sheet_url,
        "most_recent_sheet_updated_datetime": previous_update,
        "most_recent_sheet_extraction_datetime": previous_extract,
    }
    drive_modification_times = {current_sheet_id: sheet_updated_datetime}

    assert should_be_updated(deal_info, drive_modification_times) is False


def test_deal_should_be_updated_even_if_sheet_extracted_more_recently_than_latest_update():
    sheet_updated_datetime = datetime.datetime(2021, 8, 7, 12, 0, 0)
    current_sheet_id = "current-sheet-id"
    current_sheet_url = f"https://docs.google.com/spreadsheets/d/{current_sheet_id}"

    previous_update = sheet_updated_datetime + datetime.timedelta(days=-1)
    previous_extract = sheet_updated_datetime + datetime.timedelta(hours=1)
    deal_info = {
        "deal_id": 100,
        "link_to_underwriting": current_sheet_url,
        "most_recent_underwriting_sheet_url": current_sheet_url,
        "most_recent_sheet_updated_datetime": previous_update,
        "most_recent_sheet_extraction_datetime": previous_extract,
    }
    drive_modification_times = {current_sheet_id: sheet_updated_datetime}

    assert should_be_updated(deal_info, drive_modification_times) is True
