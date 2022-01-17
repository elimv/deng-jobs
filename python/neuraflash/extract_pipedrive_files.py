import click
import progressbar as pb
from dengbase.logger import logger
from snowflake.connector import DictCursor
from typing import Any, Dict, Set

from python.neuraflash import queries
from python.neuraflash.pipedrive_api import PipedriveApiError, get_meta_of_s3_files_from_pipedrive
from python.neuraflash.pipedrive_file import PipedriveFile
from python.neuraflash.utils import (
    FILE_TABLE_NAME,
    VALID_ENVIRONMENT_NAMES,
    get_sonder_snowflake_connection,
    resolve_full_table_name,
)


@click.group()
def entrypoint():
    pass


@entrypoint.command(
    name="move_files_to_s3", help="Get files from Pipedrive API and move them to Sonder S3"
)
@click.option(
    "--environment",
    type=click.Choice(VALID_ENVIRONMENT_NAMES),
    required=True,
    help=f"The target environment/database. One of {VALID_ENVIRONMENT_NAMES}",
)
def move_files_from_pipedrive_to_sonder_s3(environment: str) -> None:
    file_table_name = resolve_full_table_name(environment=environment, table=FILE_TABLE_NAME)
    create_file_table(file_table_name)

    downloaded_file_hashes, downloaded_file_ids = get_downloaded_file_info(file_table_name)
    already_downloaded_count = len(downloaded_file_ids)
    logger.info(f"Already downloaded {already_downloaded_count} files.")

    files_to_download = get_meta_of_s3_files_from_pipedrive(
        start_from=already_downloaded_count, file_ids_to_skip=downloaded_file_ids
    )
    bar = create_progress_bar(already_downloaded_files=downloaded_file_ids)
    for file_number, file_meta in enumerate(files_to_download):
        _move_file_from_pipedrive_to_s3(file_meta, downloaded_file_hashes, environment)

        # There may be more files than expected if some files are added while we're downloading
        # If there are additional files, continue processing, but don't update the progress bar
        if file_number < bar.max_value:
            bar.update(file_number)
    bar.finish()


def _move_file_from_pipedrive_to_s3(
    file_meta: Dict[str, Any],
    downloaded_file_hashes: Set[str],
    environment: str,
) -> None:
    try:
        pipedrive_file = PipedriveFile.create_from_file_info(file_meta, environment)
    except PipedriveApiError as exc:
        logger.warn(
            f"Could not create PipedriveFile object (file_id: {file_meta['id']}): "
            f"{str(exc.__cause__)}"
        )
        if file_meta["deal_id"] is not None:
            raise
    else:
        if pipedrive_file.sha256_file_hash not in downloaded_file_hashes:
            pipedrive_file.load_file_to_sonder_s3()
        pipedrive_file.record_downloaded_file_to_db()


def create_file_table(file_table_name) -> None:
    with get_sonder_snowflake_connection() as sonder_snowflake:
        sonder_snowflake.execute(queries.CREATE_FILE_TABLE_SQL, file_table_name)


def get_downloaded_file_info(file_table_name) -> tuple:
    with get_sonder_snowflake_connection() as sonder_snowflake:
        cursor = sonder_snowflake.ctx.cursor(DictCursor)
        downloaded_file_hashes = set()
        downloaded_file_ids = set()
        cursor.execute(queries.GET_LIST_OF_FILE_IDS_AND_HASHES_SQL, file_table_name)
        query_results = cursor.fetchall()
    for row in query_results:
        downloaded_file_hashes.add(row["SHA256_FILE_HASH"])
        downloaded_file_ids.add(row["PIPEDRIVE_FILE_ID"])
    return downloaded_file_hashes, downloaded_file_ids


def get_s3_file_info() -> list:
    with get_sonder_snowflake_connection() as sonder_snowflake:
        cursor = sonder_snowflake.ctx.cursor(DictCursor)
        query_results = cursor.execute(queries.GET_S3_FILE_INFO_SQL).fetchall()
    return query_results


def create_progress_bar(already_downloaded_files: list) -> pb.bar.ProgressBar:
    already_downloaded_count = len(already_downloaded_files)
    s3_file_info_from_fivetran = get_s3_file_info()
    num_of_files_left_to_download = len(s3_file_info_from_fivetran) - already_downloaded_count
    widgets = [
        pb.AdaptiveETA(),
        "\n",
        pb.Bar(),
        " ",
        pb.Percentage(),
        " ",
        pb.SimpleProgress(),
        "\n",
    ]
    bar = pb.ProgressBar(
        widgets=widgets, max_value=num_of_files_left_to_download, redirect_stdout=True
    )
    return bar


if __name__ == "__main__":
    entrypoint()
