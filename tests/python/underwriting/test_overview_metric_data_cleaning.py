from python.underwriting.google_sheets import Cell
from python.underwriting.underwriting_data_types.overview_metric_data_cleaning import (
    get_cleaner_function_for_field_type,
)


def test_text_field_cleaning_with_return_label_of_url_instead_of_hyperlink_value():
    field_type_name = "text"
    cell = Cell(value="label", link="this is a url")

    cleaner = get_cleaner_function_for_field_type(field_type_name)

    cleaned_value = cleaner(cell)

    assert cleaned_value == Cell(value="label")
