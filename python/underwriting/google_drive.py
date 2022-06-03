import json
import os
from google.oauth2 import service_account
from googleapiclient.discovery import build
from typing import Dict, Iterable, List

REQUIRED_SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
]
PAGE_SIZE = 1000  # Max is 1000, see https://developers.google.com/drive/api/v3/reference/files/list


class GoogleDriveFileLister:
    def __init__(
        self, drive_id: str, sort_order: str, fields: List[str], service_account_env_var_name: str
    ):
        self._drive_id = drive_id
        self._sort_order = sort_order
        self._fields = fields
        self._page_size = PAGE_SIZE
        self._next_page_token = None
        self._has_more_files = True

        self._credentials = self._create_credentials(
            service_account_env_var=service_account_env_var_name
        )
        self._drive = build("drive", "v3", credentials=self._credentials, cache_discovery=False)

    @staticmethod
    def _create_credentials(service_account_env_var: str) -> service_account.Credentials:
        service_account_info = json.loads(os.environ[service_account_env_var])
        credentials = service_account.Credentials.from_service_account_info(
            service_account_info, scopes=REQUIRED_SCOPES
        )
        return credentials

    def files(self) -> Iterable[Dict[str, str]]:
        while self._has_more_files:
            yield from self.get_next_batch_of_drive_files()

    def get_next_batch_of_drive_files(self) -> List[Dict[str, str]]:
        api_request = self._drive.files().list(
            supportsAllDrives=True,
            corpora="drive",
            driveId=self._drive_id,
            includeItemsFromAllDrives=True,
            orderBy=self._sort_order,
            fields=f"files({','.join(self._fields)}),nextPageToken,incompleteSearch",
            pageSize=self._page_size,
            pageToken=self._next_page_token,
        )
        response = api_request.execute()
        self._next_page_token = response.get("nextPageToken")
        self._has_more_files = self._next_page_token is not None
        return response["files"]
