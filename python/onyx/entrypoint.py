import click
from dateutil import parser

from python.onyx.file_meta import InboundFileMeta, OutboundFileMeta
from python.onyx.transfer import FileTransfer

VALID_WORK_LOADS = ["push", "pull"]
VALID_FILE_TYPES = ["PR", "PA", "PM", "PP"]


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

    if workload_type == "push":
        inbound_file_meta = InboundFileMeta(file_type=file_type, dt=parsed_date)
        file_transfer = FileTransfer(file_meta=inbound_file_meta)
        file_transfer.push(force=force)
    else:
        outbound_file_meta = OutboundFileMeta(file_type=file_type, dt=parsed_date)
        file_transfer = FileTransfer(file_meta=outbound_file_meta)
        file_transfer.pull(force=force)


def main():
    cli_entrypoint()


if __name__ == "__main__":
    main()
