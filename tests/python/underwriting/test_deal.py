import datetime
import pytest

from python.underwriting.deal import Deal
from python.underwriting.underwriting_data_types import MonthlyCashflows


@pytest.mark.parametrize("days_since_previous_update", [1, 0, -1])
def test_deal_should_always_be_updated_if_sheet_url_has_changed(mocker, days_since_previous_update):
    sheet_updated_datetime = datetime.datetime(2021, 8, 7, 12, 0, 0)
    sheet_url = "new url"

    underwriting_data = MonthlyCashflows(
        deal_id=100, spreadsheet_url=sheet_url, last_updated_datetime=sheet_updated_datetime
    )
    mocker.patch(
        "python.underwriting.underwriting_data_types.base_underwriting_data."
        "BaseUnderwritingData.from_google_sheet",
        return_value=underwriting_data,
    )

    previous_update = sheet_updated_datetime + datetime.timedelta(days=-days_since_previous_update)
    previous_extract = previous_update + datetime.timedelta(hours=1)
    deal = Deal(
        deal_id=100,
        url=sheet_url,
        most_recent_sheet_extraction_datetime=previous_extract,
        most_recent_sheet_updated_datetime=previous_update,
        most_recent_underwriting_sheet_url="old url",
        google_sheets_reader=None,
        underwriting_data_type=MonthlyCashflows,
    )
    assert deal.should_be_updated() is True


def test_deal_should_be_updated_if_sheet_has_been_updated_since_last_extraction(mocker):
    sheet_updated_datetime = datetime.datetime(2021, 8, 7, 12, 0, 0)
    sheet_url = "url"

    underwriting_data = MonthlyCashflows(
        deal_id=100, spreadsheet_url=sheet_url, last_updated_datetime=sheet_updated_datetime
    )
    mocker.patch(
        "python.underwriting.underwriting_data_types.base_underwriting_data."
        "BaseUnderwritingData.from_google_sheet",
        return_value=underwriting_data,
    )

    previous_update = sheet_updated_datetime + datetime.timedelta(days=-1)
    previous_extract = previous_update + datetime.timedelta(hours=1)
    deal = Deal(
        deal_id=100,
        url=sheet_url,
        most_recent_sheet_extraction_datetime=previous_extract,
        most_recent_sheet_updated_datetime=previous_update,
        most_recent_underwriting_sheet_url=sheet_url,
        google_sheets_reader=None,
        underwriting_data_type=MonthlyCashflows,
    )
    assert deal.should_be_updated() is True


def test_deal_should_not_be_updated_if_sheet_has_not_been_updated_since_last_extraction(mocker):
    sheet_updated_datetime = datetime.datetime(2021, 8, 7, 12, 0, 0)
    sheet_url = "url"

    underwriting_data = MonthlyCashflows(
        deal_id=100, spreadsheet_url=sheet_url, last_updated_datetime=sheet_updated_datetime
    )
    mocker.patch(
        "python.underwriting.underwriting_data_types.base_underwriting_data."
        "BaseUnderwritingData.from_google_sheet",
        return_value=underwriting_data,
    )

    previous_update = sheet_updated_datetime
    previous_extract = previous_update + datetime.timedelta(hours=1)
    deal = Deal(
        deal_id=100,
        url=sheet_url,
        most_recent_sheet_extraction_datetime=previous_extract,
        most_recent_sheet_updated_datetime=previous_update,
        most_recent_underwriting_sheet_url=sheet_url,
        google_sheets_reader=None,
        underwriting_data_type=MonthlyCashflows,
    )
    assert deal.should_be_updated() is False


def test_deal_should_be_updated_even_if_sheet_extracted_more_recently_than_latest_update(mocker):
    sheet_updated_datetime = datetime.datetime(2021, 8, 7, 12, 0, 0)
    sheet_url = "url"

    underwriting_data = MonthlyCashflows(
        deal_id=100, spreadsheet_url=sheet_url, last_updated_datetime=sheet_updated_datetime
    )
    mocker.patch(
        "python.underwriting.underwriting_data_types.base_underwriting_data."
        "BaseUnderwritingData.from_google_sheet",
        return_value=underwriting_data,
    )

    previous_update = sheet_updated_datetime + datetime.timedelta(days=-1)
    previous_extract = sheet_updated_datetime + datetime.timedelta(hours=1)
    deal = Deal(
        deal_id=100,
        url=sheet_url,
        most_recent_sheet_extraction_datetime=previous_extract,
        most_recent_sheet_updated_datetime=previous_update,
        most_recent_underwriting_sheet_url=sheet_url,
        google_sheets_reader=None,
        underwriting_data_type=MonthlyCashflows,
    )
    assert deal.should_be_updated() is True
