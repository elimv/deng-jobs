import json
import pytest

from python.underwriting import google_drive


@pytest.fixture
def single_batch():
    batches = [
        [
            {
                "id": "sheet-1-id",
                "webViewLink": "sheet-1-url",
                "modifiedTime": "2021-10-01T22:16:35.163Z",
            },
            {
                "id": "sheet-2-id",
                "webViewLink": "sheet-2-url",
                "modifiedTime": "2021-10-01T22:20:01.002Z",
            },
        ]
    ]
    return batches


@pytest.fixture
def two_batches():
    batches = [
        [
            {
                "id": "sheet-1-id",
                "webViewLink": "sheet-1-url",
                "modifiedTime": "2021-10-01T22:16:35.163Z",
            },
            {
                "id": "sheet-2-id",
                "webViewLink": "sheet-2-url",
                "modifiedTime": "2021-10-01T22:20:01.002Z",
            },
        ],
        [
            {
                "id": "sheet-3-id",
                "webViewLink": "sheet-3-url",
                "modifiedTime": "2021-10-01T22:16:35.163Z",
            },
        ],
    ]
    return batches


@pytest.mark.parametrize("batch_fixture_name", ["single_batch", "two_batches"])
def test_list_google_drive_files(mocker, monkeypatch, batch_fixture_name, request):
    batches = request.getfixturevalue(batch_fixture_name)
    expected_num_calls = len(batches)
    expected_num_records = sum(len(batch) for batch in batches)

    mocker.patch.object(google_drive.service_account.Credentials, "from_service_account_info")

    monkeypatch.setenv("SERVICE-ACCOUNT", json.dumps({"service_account_info": ""}))
    file_lister = google_drive.GoogleDriveFileLister(
        drive_id="test-drive-id",
        sort_order="sort-key",
        fields=["field-1", "field-2"],
        service_account_env_var_name="SERVICE-ACCOUNT",
    )

    def mocked():
        batch = batches.pop(0)
        file_lister._has_more_files = bool(batches)
        return batch

    mocker.patch.object(file_lister, "get_next_batch_of_drive_files", side_effect=mocked)

    num_records = 0
    for _ in file_lister.files():
        num_records += 1

    assert len(file_lister.get_next_batch_of_drive_files.call_args_list) == expected_num_calls
    assert num_records == expected_num_records
