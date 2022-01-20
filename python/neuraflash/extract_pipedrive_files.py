import click
import multiprocessing
import progressbar as pb
from dengbase.logger import logger
from typing import Any, Dict, List

from python.neuraflash import queries
from python.neuraflash.pipedrive_api import PipedriveApiError
from python.neuraflash.pipedrive_file import PipedriveFile
from python.neuraflash.utils import (
    FILE_TABLE_NAME,
    VALID_ENVIRONMENT_NAMES,
    get_sonder_snowflake_connection,
    resolve_full_table_name,
)

NUM_PROCESSES = 16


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
    create_file_table(environment=environment)

    files_to_download = get_meta_of_s3_files_from_snowflake(environment=environment)
    bar = create_progress_bar(number_of_files_to_download=len(files_to_download))

    def update_progressbar(_):
        bar.update(bar.value + 1)

    with multiprocessing.Pool(processes=NUM_PROCESSES, maxtasksperchild=20) as pool:
        for file_meta in files_to_download:
            pool.apply_async(
                _move_file_from_pipedrive_to_s3,
                args=(file_meta, environment),
                callback=update_progressbar,
            )
        pool.close()
        pool.join()
    bar.finish()


def get_meta_of_s3_files_from_snowflake(environment: str) -> List[Dict[str, Any]]:
    query = """
    SELECT DISTINCT file.*
    FROM prod_repl.pipedrive.file
    LEFT JOIN IDENTIFIER(%s) AS extracted
        ON extracted.pipedrive_file_id = file.id
    WHERE extracted.pipedrive_file_id IS NULL
        AND remote_location = 's3'
        AND active_flag = TRUE
    ORDER BY file.id ASC
    """
    full_table_name = resolve_full_table_name(environment=environment, table=FILE_TABLE_NAME)
    with get_sonder_snowflake_connection() as sonder_snowflake:
        rows = sonder_snowflake.ret_query(
            query, params=(full_table_name,), column_name_tolower=True
        )
    return rows


def _move_file_from_pipedrive_to_s3(
    file_meta: Dict[str, Any],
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
        pipedrive_file.load_file_to_sonder_s3()
        pipedrive_file.record_downloaded_file_to_db()


def create_file_table(environment: str) -> None:
    full_table_name = resolve_full_table_name(environment=environment, table=FILE_TABLE_NAME)
    with get_sonder_snowflake_connection() as sonder_snowflake:
        sonder_snowflake.execute(queries.CREATE_FILE_TABLE_SQL, full_table_name)


def create_progress_bar(number_of_files_to_download: int) -> pb.bar.ProgressBar:
    widgets = [
        pb.ETA(),
        "\n",
        pb.Bar(),
        " ",
        pb.Percentage(),
        " ",
        pb.SimpleProgress(),
        "\n",
    ]
    bar = pb.ProgressBar(
        widgets=widgets, max_value=number_of_files_to_download, redirect_stdout=True
    )
    return bar


if __name__ == "__main__":
    entrypoint()
