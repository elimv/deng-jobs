import click
import datetime
import os
import tempfile
import zipfile
from dengbase.aws.s3_hook import S3Hook
from typing import Any, Dict, Iterable, List

from python.neuraflash.utils import (
    FILE_TABLE_NAME,
    S3_BUCKET_NAME,
    S3_KEY_PREFIX_BY_ENVIRONMENT,
    VALID_ENVIRONMENT_NAMES,
    get_sonder_snowflake_connection,
    resolve_full_table_name,
)

BATCH_SIZE = 1000
JOB_START_UTC = datetime.datetime.utcnow()
JOB_EXEC_DATE = JOB_START_UTC.strftime("%Y-%m-%d")
JOB_REFERENCE_TIMESTAMP = JOB_START_UTC.strftime("%Y_%m_%d-%H-%M-%S.%f")[:-3]


def get_number_of_batches(batch_size: int, environment: str) -> int:
    number_of_files = _get_number_of_files_from_database(environment)
    return _compute_number_of_batches(batch_size, number_of_files)


def _get_number_of_files_from_database(environment: str) -> int:
    full_table_name = resolve_full_table_name(environment=environment, table=FILE_TABLE_NAME)
    query = "SELECT COUNT(*) AS number_of_files FROM IDENTIFIER(%s)"

    with get_sonder_snowflake_connection() as sonder_snowflake:
        rows = sonder_snowflake.ret_query(
            query, params=(full_table_name,), column_name_tolower=True
        )

    number_of_files = rows[0]["number_of_files"]
    return number_of_files


def _compute_number_of_batches(batch_size: int, number_of_files: int) -> int:
    quotient, remainder = divmod(number_of_files, batch_size)
    return quotient + bool(remainder)


def get_s3_prefix(environment: str) -> str:
    s3_key = (
        f"{S3_KEY_PREFIX_BY_ENVIRONMENT[environment]}/zipped_file_batches/"
        f"{JOB_EXEC_DATE}/{JOB_REFERENCE_TIMESTAMP}"
    )
    return s3_key


def upload_zipfile_to_s3(environment: str, zip_file_path: str) -> None:
    prefix = get_s3_prefix(environment=environment)
    s3_key = f"{prefix}/{zip_file_path}"

    s3_hook = S3Hook()
    s3_hook.load_file(filename=zip_file_path, bucket_name=S3_BUCKET_NAME, key=s3_key)


def prepare_zipfile(batch_number: int, number_of_batches: int, local_files: List[str]) -> str:
    zip_file_name = _get_zip_file_name(batch_number, number_of_batches)
    with zipfile.ZipFile(zip_file_name, "w") as myzip:
        for local_file in local_files:
            myzip.write(local_file, os.path.basename(local_file))
    return zip_file_name


def get_file_batches(environment: str, batch_size: int) -> Iterable[List[Dict[str, Any]]]:
    full_table_name = resolve_full_table_name(environment=environment, table=FILE_TABLE_NAME)
    query = """
    SELECT *
    FROM IDENTIFIER(%s)
    ORDER BY pipedrive_file_id ASC
    """
    sonder_snowflake = get_sonder_snowflake_connection()
    rows = sonder_snowflake.ret_query(query, params=(full_table_name,), column_name_tolower=True)
    number_of_batches = _compute_number_of_batches(batch_size, number_of_files=len(rows))
    for batch_number in range(number_of_batches):
        yield rows[batch_number * batch_size : (batch_number + 1) * batch_size]


def download_files_locally(batch: List[Dict[str, Any]], local_directory: str) -> List[str]:
    local_file_paths = []

    s3_hook = S3Hook()
    for file_info in batch:
        s3_key = file_info["s3_key"]
        local_path = os.path.join(local_directory, os.path.basename(s3_key))
        s3_hook.download_file(bucket_name=S3_BUCKET_NAME, key=s3_key, download_file=local_path)
        local_file_paths.append(local_path)

    return local_file_paths


@click.command()
@click.option(
    "--environment",
    type=click.Choice(VALID_ENVIRONMENT_NAMES),
    required=True,
    help=f"The target environment/database. One of {VALID_ENVIRONMENT_NAMES}",
)
def main(environment: str):
    number_of_batches = get_number_of_batches(environment=environment, batch_size=BATCH_SIZE)
    for batch_number, batch in enumerate(
        get_file_batches(environment=environment, batch_size=BATCH_SIZE), 1
    ):
        with tempfile.TemporaryDirectory() as temporary_directory:
            local_files = download_files_locally(batch, local_directory=temporary_directory)
            zip_file_path = prepare_zipfile(batch_number, number_of_batches, local_files)

            upload_zipfile_to_s3(environment=environment, zip_file_path=zip_file_path)


def _get_zip_file_name(batch_number, number_of_batches):
    zip_file_name = f"pipedrive-files_batch-{batch_number:03}-of-{number_of_batches:03}.zip"
    return zip_file_name


if __name__ == "__main__":
    main()
