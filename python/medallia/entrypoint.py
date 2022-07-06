import click
from dateutil import parser

from python.medallia.driver import FileTransfer, FileTransferMeta

VALID_WORK_LOADS = ["push", "pull"]
VALID_FILE_TYPES = ["sonder", "guest", "airbnb", "star_rating"]


@click.command()
@click.option(
    "--workload-type",
    "-w",
    required=True,
    type=click.Choice(VALID_WORK_LOADS, case_sensitive=False),
)
@click.option(
    "--file-type", "-f", required=True, type=click.Choice(VALID_FILE_TYPES, case_sensitive=True)
)
@click.option("--date", "-d", required=True, type=str)
def cli_entrypoint(workload_type: str, file_type: str, date: str):
    try:
        parsed_date = parser.parse(date)
    except parser.ParserError:
        raise ValueError(f"{date} is not a valid date")

    file_transfer_meta = FileTransferMeta.from_file_type(file_type=file_type, dt=parsed_date)
    file_transfer = FileTransfer(file_transfer_meta=file_transfer_meta)

    if workload_type == "push":
        file_transfer.push()
    else:
        file_transfer.pull()


def main():
    cli_entrypoint()


if __name__ == "__main__":
    main()
