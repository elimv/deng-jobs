import os
import requests
from dengbase.logger import logger
from typing import Dict, Generator, Union

API_TOKEN = os.environ["PIPEDRIVE_API_TOKEN"]
BASE_URL = "https://sonder4.pipedrive.com/v1/"


class PipedriveApiError(Exception):
    pass


def get_meta_of_s3_files_from_pipedrive(start_from: int, file_ids_to_skip: set) -> Generator:

    endpoint = "files"
    query: Dict[str, Union[str, int]] = {
        "api_token": API_TOKEN,
        "include_deleted_files": 0,
        "sort": "id",
        "start": start_from,
    }
    request_url = BASE_URL + endpoint

    while True:
        response = requests.get(request_url, params=query)
        response.raise_for_status()
        response_json = response.json()
        results = filter_non_s3_and_downloaded_file_info(response_json, file_ids_to_skip)
        for result in results:
            yield result
        pagination_data = response_json["additional_data"]["pagination"]
        if not pagination_data["more_items_in_collection"]:
            break
        query["start"] = pagination_data["next_start"]


def get_file_info_from_pipedrive(file_id: int) -> dict:

    endpoint = f"files/{file_id}"
    query = {"api_token": API_TOKEN}
    request_url = BASE_URL + endpoint
    response = requests.get(request_url, params=query)
    response.raise_for_status()
    response_json = response.json()["data"]

    return response_json


def filter_non_s3_and_downloaded_file_info(
    all_files_api_response: dict, downloaded_file_ids: set
) -> list:
    response_data = all_files_api_response["data"]
    if not response_data:
        return []
    filtered_file_info = [
        file_info
        for file_info in response_data
        if file_info["remote_location"] == "s3" and file_info["id"] not in downloaded_file_ids
    ]
    return filtered_file_info


def download_file_from_pipedrive(file_id: int) -> bytes:
    endpoint = f"files/{file_id}/download"
    query = {"api_token": API_TOKEN}
    request_url = BASE_URL + endpoint

    logger.info(f"Downloading file id {file_id}")
    response = requests.get(request_url, params=query)
    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError as exc:
        raise PipedriveApiError(f"Could not download attachment file (file ID: {file_id})") from exc
    file_bytes = response.content
    return file_bytes
