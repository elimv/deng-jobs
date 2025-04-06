import click
import logging
from datetime import UTC, datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger

logger.setLevel(logging.INFO)


class AirdnaDispatcher:
    def __init__(self, destination_bucket: str):
        self.source_bucket_name = "airdna-data-feed"
        self.destination_bucket = destination_bucket
        self.source_prefix = "Raw_data_stream_dc"

        self.file_type = "csv"
        self.s3_hook = S3Hook()
        self.file_prefix_map = {
            "airdna_booking_daily_forward_export": "daily_calendars",
            "airdna_property_export_sonder": "daily_properties",
            "_forward_v3": "daily_calendars_v3",
            "_property_v3": "daily_properties_v3",
            # Temporary file map below till Airdna fix below error.
            # Remove fixes file name error from sonder_rosemarybeach_property
            # to sonder_rosemarybeach_property_extended
            "sonder_rosemarybeach_property": "daily_properties_new",
            "_Property_": "monthly_extended_properties",
            "_Daily_": "monthly_historic_bookings",
            "_Monthly_": "monthly_performance",
        }
        self.destination_key_type = "airdna"
        self.utc_now = datetime.now(UTC)

    def _move_object_to_destinations(
        self,
        source_bucket_key: str,
        destination_bucket_key: str,
        source_bucket_name: str,
        destination_bucket_name: str,
    ):

        self.s3_hook.copy(
            source_bucket_key,
            destination_bucket_key,
            source_bucket_name,
            destination_bucket_name,
        )

        logger.info(
            f"Copied {source_bucket_name}/{source_bucket_key} to "
            f"{destination_bucket_name}/{destination_bucket_key}"
        )

        response = self.s3_hook.delete_objects(source_bucket_name, source_bucket_key)
        logger.info(f"Deleted {source_bucket_name}/{source_bucket_key}")

        return response

    def _generate_destination_keys(self, source_key):
        actual_file_name = source_key.split("/")[-1].replace("+", "_")

        destination_key_new_working = None
        for expected_file_prefix in self.file_prefix_map:
            if expected_file_prefix in actual_file_name:
                destination_key_prefix = self.file_prefix_map[expected_file_prefix]
                destination_key_new_working = (
                    f"{self.destination_key_type}/working/{destination_key_prefix}/"
                    f"{datetime.strftime(self.utc_now, '%Y-%m-%d')}/"
                    f"{self.utc_now.strftime('%Y_%m_%d-%H-%M-%S.%f')[:-3]}/{actual_file_name}"
                )
                break

        # if destination_key_new_working is None:
        #     logger.error(
        #         f"Source key: {source_key} has a file name which doesn't "
        #         f"map to any of our expected prefixes"
        #     )
        #     return None

        return destination_key_new_working

    def copy_files(self):

        s3_keys = self.s3_hook.list_keys(
            bucket_name=self.source_bucket_name, prefix=self.source_prefix
        )

        for source_key in s3_keys:
            if self.file_type not in source_key:
                logger.info(f"Skipping {source_key} as it is not a {self.file_type} file")
                continue

            destination_bucket_key = self._generate_destination_keys(source_key)
            if destination_bucket_key is not None:
                self._move_object_to_destinations(
                    source_key,
                    destination_bucket_key,
                    self.source_bucket_name,
                    self.destination_bucket,
                )
                logger.info(f"moved file from {source_key} to {destination_bucket_key}")
            else:
                logger.info(f"{destination_bucket_key} is None. Skipping move file {source_key}")

        # if files_with_unexpected_names is True:
        #     raise Exception(
        #         "There are files in s3://airdna-data-feed/archive_dc whose files names "
        #         "don't match our expected prefixes. Please check above logs for the file name"
        #     )


@click.command("AirDNA data transfer command")
@click.option(
    "--destination_bucket",
    type=str,
    help="Specify s3 bucket name where the Airdna files should be copied to",
    required=True,
)
def main(destination_bucket: str):
    airdna = AirdnaDispatcher(destination_bucket)
    airdna.copy_files()


if __name__ == "__main__":
    main()
