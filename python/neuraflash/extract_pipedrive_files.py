import click
import progressbar as pb
import time
from dengbase.logger import logger
from threading import Thread
from typing import List

from python.neuraflash import queries
from python.neuraflash.pipedrive_api import (
    get_file_info_from_pipedrive,
    get_meta_of_s3_files_from_pipedrive,
)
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
    sonder_snowflake, cursor = get_sonder_snowflake_connection()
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
        pipedrive_file = PipedriveFile(file_meta, environment)
        pipedrive_file.download_file_from_pipedrive()
        if pipedrive_file.sha256_file_hash not in downloaded_file_hashes:
            pipedrive_file.load_file_to_sonder_s3()
        pipedrive_file.record_downloaded_file_to_db()
        bar.update(file_number)
    cursor.close()
    sonder_snowflake.ctx.close()
    bar.finish()


def create_file_table(file_table_name) -> None:
    sonder_snowflake, _ = get_sonder_snowflake_connection()
    sonder_snowflake.execute(queries.CREATE_FILE_TABLE_SQL, file_table_name)
    sonder_snowflake.ctx.close()


def get_downloaded_file_info(file_table_name) -> tuple:
    sonder_snowflake, cursor = get_sonder_snowflake_connection()
    downloaded_file_hashes = set()
    downloaded_file_ids = set()
    cursor.execute(queries.GET_LIST_OF_FILE_IDS_AND_HASHES_SQL, file_table_name)
    query_results = cursor.fetchall()
    for row in query_results:
        downloaded_file_hashes.add(row["SHA256_FILE_HASH"])
        downloaded_file_ids.add(row["PIPEDRIVE_FILE_ID"])
    cursor.close()
    sonder_snowflake.ctx.close()
    return downloaded_file_hashes, downloaded_file_ids


def get_s3_file_info_from_fivetran() -> list:
    sonder_snowflake, cursor = get_sonder_snowflake_connection()
    query_results = cursor.execute(queries.GET_S3_FILE_INFO_SQL).fetchall()
    cursor.close()
    sonder_snowflake.ctx.close()
    return query_results


def create_progress_bar(already_downloaded_files: list) -> pb.bar.ProgressBar:
    already_downloaded_count = len(already_downloaded_files)
    s3_file_info_from_fivetran = get_s3_file_info_from_fivetran()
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
