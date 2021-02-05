import click
from dateutil import parser

VALID_WORKLOAD_TYPES = set(("guest", "airdna"))


@click.command()
@click.option("--date", "-d", required=True, type=str)
@click.option("--workload_type", "-w", required=True, type=str)
def cli_entrypoint(date: str, workload_type: str):
    if workload_type not in VALID_WORKLOAD_TYPES:
        raise ValueError(f"{workload_type} is not a valid upload_type")

    try:
        parsed_date = parser.parse(date)
    except parser.ParserError:
        raise ValueError(f"{date} is not a valid date")

    if workload_type == "guest":
        from python.medallia.guest import driver
    else:
        raise ValueError("driver not found for {workload_type}")

    driver(date=parsed_date)


def main():
    cli_entrypoint()


if __name__ == "__main__":
    main()
