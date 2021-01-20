import os
import pandas as pd


def extract_importio(extractor_id):
    url = (
        "https://data.import.io/extractor/"
        + extractor_id
        + "/csv/latest"
        + "?_apikey="
        + _import_io_api_key()
    )
    # print(url)
    return pd.read_csv(url)


def _import_io_api_key():
    return os.getenv("IMPORTIO_API_KEY")
