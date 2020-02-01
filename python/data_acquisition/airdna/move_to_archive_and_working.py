import os
import requests
from s3_hook import S3Hook


class AirdnaDispatcher():
    def __init__(self):
        self.source_bucket_name = 'airdna-data-feed'
        self.source_prefix = 'Raw_data_stream_dc'
        self.archive_prefix = 'archive_dc'
        self.file_type = 'csv'
        self.s3_hook = S3Hook()
        self.file_prefix_map = {
            'airdna_booking_daily_forward_export': 'daily_calendars',
            'airdna_property_export_sonder': 'daily_properties',
            '_forward_': 'daily_calendars_new',
            '_property_extended_': 'daily_properties_new',
            # Temporary file map below till Airdna fix below error. Remove fixes file name error from sonder_rosemarybeach_property to sonder_rosemarybeach_property_extended
            'sonder_rosemarybeach_property': 'daily_properties_new',
            '_Property_': 'monthly_extended_properties',
            '_Daily_': 'monthly_historic_bookings',
            '_Monthly_': 'monthly_performance'
        }
        self.destination_key_type = 'airdna'

    def _move_object_to_destinations(self,
                                     source_bucket_key,
                                     destination_bucket_keys,
                                     source_bucket_name=None,
                                     destination_bucket_name=None,
                                     source_version_id=None):
        if not isinstance(destination_bucket_keys, list):
            destination_bucket_keys = [destination_bucket_keys]
        for destination_bucket_key in destination_bucket_keys:
            print("Working on source: {}/{} and destination_key: {}/{}".format(
                source_bucket_name, source_bucket_key, destination_bucket_name,
                destination_bucket_key))
            response = self.s3_hook.copy_object(source_bucket_key,
                                                destination_bucket_key,
                                                source_bucket_name,
                                                destination_bucket_name)

            if response['ResponseMetadata']['HTTPStatusCode'] != 200:
                raise e
            else:
                print("Copied {}/{} to {}".format(source_bucket_name,
                                                  source_bucket_key,
                                                  destination_bucket_key))

        response = self.s3_hook.delete_objects(source_bucket_name,
                                               source_bucket_key)
        print("Deleted {}/{}".format(source_bucket_name, source_bucket_key))
        return response

    def _generate_destination_keys(self, source_key):
        actual_file_name = source_key.split('/')[-1].replace("+", "_")
        report_date = actual_file_name[-14:-4]
        destination_old_key = None
        destination_key_archive = None
        destination_key_old_working = None
        destination_key_new_working = None
        for expected_file_prefix in self.file_prefix_map:
            if expected_file_prefix in actual_file_name:
                destination_key_prefix = self.file_prefix_map[
                    expected_file_prefix]
                destination_old_key = f's3://sonder-ds-datalake/datalake-dev/{self.destination_key_type}/{destination_key_prefix}/report_date={report_date}/{actual_file_name}'
                destination_key_old_working = f's3://sonder-ds-datalake/datalake-dev/{self.destination_key_type}/{destination_key_prefix}/working/{actual_file_name}'
                destination_key_archive = 's3://{}'.format(
                    self.source_bucket_name) + '/' + source_key.replace(
                        self.source_prefix, "archive_dc")
                destination_key_new_working = f's3://sonder-datalake-prod/{self.destination_key_type}/working/{destination_key_prefix}/{actual_file_name}'
        if destination_old_key is None or destination_key_new_working is None or destination_key_old_working is None or destination_key_archive is None:
            print("Send datadog alert to pagerduty")

        if destination_old_key is None or destination_key_new_working is None or destination_key_old_working is None or destination_key_archive is None:
            print("####################ERROR#################")
            print(
                "Source key: {} has a file name which doesn't map to any of our expected prefixes"
                .format(source_key))
            print("####################ERROR#################")
            return None

        return [
            destination_old_key, destination_key_new_working,
            destination_key_old_working, destination_key_archive
        ]

    def main(self):
        s3_keys = self.s3_hook.list_keys(bucket_name=self.source_bucket_name,
                                         prefix=self.source_prefix)
        files_with_unexpected_names = False
        for source_key in s3_keys:
            if self.file_type not in source_key:
                print("Skipping {} as it is not a {} file".format(
                    source_key, self.file_type))
                continue
            destination_bucket_keys = self._generate_destination_keys(
                source_key)

            if destination_bucket_keys is not None:
                try:
                    self._move_object_to_destinations(source_key,
                                                      destination_bucket_keys,
                                                      self.source_bucket_name)
                except Exception as e:
                    print(e)
            else:
                files_with_unexpected_names = True
        if files_with_unexpected_names is True:
            raise Exception(
                "There are files in s3://airdna-data-feed/archive_dc whose files names don't match our expected prefixes. Please check above logs for the file name"
            )


airdna = AirdnaDispatcher()
airdna.main()
