import os
import requests
from dengbase.logger import logger
from typing import Any, Dict

API_TOKEN = os.environ["PIPEDRIVE_API_TOKEN"]
BASE_URL = "https://sonder4.pipedrive.com/v1/"


class PipedriveApiError(Exception):
    pass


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


def retrieve_file_metadata_from_pipedrive(file_id: int) -> Dict[str, Any]:
    endpoint = f"files/{file_id}"
    query = {"api_token": API_TOKEN}
    request_url = BASE_URL + endpoint

    logger.info(f"Getting metadata for file id {file_id}")
    response = requests.get(request_url, params=query)
    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError as exc:
        raise PipedriveApiError(f"Could not retrieve file metadata (file ID: {file_id})") from exc
    file_metadata = response.json()
    return file_metadata["data"]
