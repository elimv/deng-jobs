import click
import dotenv
import json
import pygsheets
from typing import Any, Dict

from python.underwriting.google_sheets import GoogleSheets

dotenv.load_dotenv()


def get_unformatted_value_object(cell: pygsheets.Cell) -> Dict[str, Any]:
    unformatted_value = cell.value_unformatted

    if isinstance(unformatted_value, (float, int)):
        value_type = "numberValue"
    elif isinstance(unformatted_value, (bool,)):
        value_type = "booleanValue"
    elif isinstance(unformatted_value, str):
        value_type = "stringValue"
    else:
        value_type = "errorValue"
    return {value_type: unformatted_value}


@click.command()
@click.option("--url", help="URL of the google sheet to extract", required=True)
@click.option("--sheet-name", help="Name of the tab to extract", required=True)
@click.option("--output-file", help="Name of the file to write", required=True)
def main(url: str, sheet_name: str, output_file: str):
    google_sheets_reader = GoogleSheets(
        service_account_env_var_name="UNDERWRITING_MODEL_DATA_READER_SERVICE_ACCOUNT"
    )
    sheet = google_sheets_reader.client.open_by_url(url)
    worksheet = sheet.worksheet_by_title(sheet_name)
    data = worksheet.get_all_values(returnas="cell")

    sheet_json = []
    for row in data:
        row_json = []
        for cell in row:
            cell_json = cell.get_json()
            cell_json["formattedValue"] = cell.value
            cell_json["effectiveValue"] = get_unformatted_value_object(cell)

            format_keys = cell_json.get("userEnteredFormat", {}).keys()
            if "textFormat" in format_keys:
                to_remove = [
                    key
                    for key in cell_json["userEnteredFormat"]["textFormat"].keys()
                    if key != "link"
                ]
                for key in to_remove:
                    del cell_json["userEnteredFormat"]["textFormat"][key]
                if not cell_json["userEnteredFormat"]["textFormat"]:
                    del cell_json["userEnteredFormat"]["textFormat"]

            to_remove = [key for key in format_keys if key != "textFormat"]
            for key in to_remove:
                del cell_json["userEnteredFormat"][key]
            if not cell_json["userEnteredFormat"]:
                del cell_json["userEnteredFormat"]

            cell_json["userEnteredValue"] = {
                k: str(v) for k, v in cell_json["effectiveValue"].items()
            }

            row_json.append(cell_json)
        sheet_json.append(row_json[:3])

    with open(output_file, "w") as ff:
        json.dump(sheet_json, ff, indent=True, sort_keys=True)


if __name__ == "__main__":
    main()
