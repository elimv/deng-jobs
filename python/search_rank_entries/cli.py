import sys
import click
from . import transformer

from .extractor import extract_importio
from .loader import load
from .constants import EXTRACTORS
from dengbase.util import Util

LOG = Util.get_logger(__name__)


@click.command()
@click.argument("channel")
def main(channel):
    LOG.info("Extracting data from Import.io...")
    extractor_id = EXTRACTORS[channel]
    raw_df = extract_importio(extractor_id)

    LOG.info("Transforming data for '{channel}'...".format(channel=channel))
    output_df = _transform(channel, raw_df)
    if output_df is None:
        LOG.info("The transformation '{channel}' isn't implemented.".format(
            channel=channel))
    else:
        load(output_df, channel)


def _transform(channel, raw_df):
    if channel == "homeaway":
        return transformer.homeaway(raw_df)
    elif channel == "trip_advisor":
        return transformer.trip_advisor(raw_df)
    elif channel == "airbnb":
        return transformer.airbnb(raw_df)
    elif channel == "bookingcom":
        return transformer.bookingcom(raw_df)
    elif channel == "expedia":
        return transformer.expedia(raw_df)
    else:
        pass


if __name__ == "__main__":
    main()
