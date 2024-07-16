import click
from datetime import datetime, timedelta
from dengbase.util import Util

from python.data_acquisition.airdna.precheck import DailyFileCheck


@click.option(
    "--bucket",
    type=str,
    help="Specify s3 bucket name where the Airdna files are located at",
    required=True,
)
@click.option(
    "--database",
    type=str,
    help="Specify database name",
    required=True,
)
@click.command(help="check archive prefix for previous day ingestion")
def check_archived_files(bucket: str, database: str):

    LOG = Util.get_logger(__name__)

    yesterday = datetime.utcnow() - timedelta(days=1)
    cal_dfc = DailyFileCheck("calendar_snapshots", yesterday, bucket, database)
    prop_dfc = DailyFileCheck("daily_properties", yesterday, bucket, database)

    LOG.info(f"Checking if archived file exists for {yesterday.strftime('%Y-%m-%d')}")

    if len(cal_dfc.archived_files_to_check) == 0 or len(prop_dfc.archived_files_to_check) == 0:
        raise ValueError(
            f"For {yesterday.strftime('%Y-%m-%d')}, {len(cal_dfc.archived_files_to_check)} "
            f"calendar files have been ingested, {len(prop_dfc.archived_files_to_check)} "
            f"property files have been ingested."
        )
    else:
        LOG.info(
            f"For {yesterday.strftime('%Y-%m-%d')}, {len(cal_dfc.archived_files_to_check)} "
            f"calendar files have been ingested, {len(prop_dfc.archived_files_to_check)} "
            f"property files have been ingested."
        )


if __name__ == "__main__":
    check_archived_files()
