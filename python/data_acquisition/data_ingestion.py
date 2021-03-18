import click
import pathlib
from dengbase.ingestion.pipeline import Pipeline
from dengbase.util import Util


@click.option(
    "--environment",
    "-E",
    type=click.Choice(["dev", "stage", "production"], case_sensitive=False),
    help='Which environment this is using. Should be "dev", "stage" or "production"',
)
@click.argument("config_dir", type=click.Path(exists=True))
@click.command(help="Launch a data ingestion job")
def main(environment, config_dir):

    logger = Util.get_logger(__name__)

    if not environment:
        environment = "dev"
        logger.info("No environment specified, default to dev")

    directory = pathlib.Path(config_dir).absolute()
    pipeline = Pipeline(directory)
    pipeline.run(environment)


if __name__ == "__main__":
    main()
