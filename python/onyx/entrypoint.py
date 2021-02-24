import click
from dateutil import parser

from python.onyx.queries.retrival_queries import PE_QUERY, PM_QUERY
from python.onyx.snowflake_to_sftp import driver


@click.command()
@click.option("--date", "-d", required=True, type=str)
@click.option("workload_type", required=True, type=str)
def cli_entrypoint(date: str, workload_type: str):
    try:
        parsed_date = parser.parse(date)
    except parser.ParserError:
        raise ValueError(f"{date} is not a valid date")

    if workload_type == "pe":
        query = PE_QUERY
    elif workload_type == "pm":
        query = PM_QUERY

    driver(query=query, date=parsed_date)


def main():
    cli_entrypoint()


if __name__ == "__main__":
    main()
