import click
from dateutil import parser
from dengbase.logger import logger

from python.onyx.alert import alert
from python.onyx.db import initialize
from python.onyx.file_meta import FileType, InboundFileMeta, OutboundFileMeta
from python.onyx.transfer import FileTransfer

VALID_WORK_LOADS = ["push", "pull", "alert"]
VALID_FILE_TYPES = ["PR", "PM", "RJ", "DP"]


@click.command()
@click.option(
    "--workload-type",
    required=True,
    type=click.Choice(VALID_WORK_LOADS, case_sensitive=False),
)
@click.option(
    "--file-type", required=True, type=click.Choice(VALID_FILE_TYPES, case_sensitive=True)
)
@click.option("--date", required=True, type=str)
@click.option("--force", required=True, is_flag=True)
def cli_entrypoint(workload_type: str, file_type: str, date: str, force: bool):
    try:
        parsed_date = parser.parse(date)
    except parser.ParserError:
        raise ValueError(f"{date} is not a valid date")

    file_type_kls = FileType.from_file_type(file_type=file_type)

    initialize()

    if workload_type == "push":
        inbound_file_meta = InboundFileMeta(file_type=file_type_kls, dt=parsed_date)
        file_transfer = FileTransfer(file_meta=inbound_file_meta)
        file_transfer.push(force=force)
    elif workload_type == "pull":
        outbound_file_meta = OutboundFileMeta(file_type=file_type_kls, dt=parsed_date)
        file_transfer = FileTransfer(file_meta=outbound_file_meta)
        file_transfer.pull(force=force)
    else:
        outbound_file_meta = OutboundFileMeta(file_type=file_type_kls, dt=parsed_date)
        file_transfer = FileTransfer(file_meta=outbound_file_meta)
        if file_transfer.exists_file_sftp():
            alert(file_meta=outbound_file_meta)
        else:
            logger.info(f"No file matchin {file_transfer.file_meta.file_name_regex} found on SFTP")


if __name__ == "__main__":
    cli_entrypoint()
