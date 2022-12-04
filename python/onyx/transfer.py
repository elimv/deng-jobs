import os
import re
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from dengbase.sftp_hook import SFTPOperation
from pathlib import Path
from typing import List

from python.onyx.batch import Batch
from python.onyx.db import provide_session
from python.onyx.file_meta import FileMeta
from python.onyx.utils import (
    get_s3_backup_bucket_name,
    get_sftp_secret_name,
    get_snowflake_secret_name,
)
from python.utils.hook_adapter import get_sftp_hook_from_secret


class FileTransfer:
    def __init__(self, file_meta: FileMeta):
        self.file_meta = file_meta

    @property
    def sftp_secret_name(self) -> str:
        return get_sftp_secret_name()

    @property
    def snowflake_secret_name(self) -> str:
        return get_snowflake_secret_name()

    @property
    def s3_backup_bucket_name(self) -> str:
        return get_s3_backup_bucket_name()

    def get_batch(self) -> Batch:
        return Batch(file_meta=self.file_meta)

    @provide_session
    def write_csv_file_from_snowflake(self, filename: str = None, session=None):
        # https://bugs.python.org/issue33123
        file_path_str = filename or self.file_meta.file_name
        file_path = Path(file_path_str)

        try:
            file_path.unlink()
        except FileNotFoundError:
            pass

        batch = self.get_batch()
        batch.retrieve_records_from_snowflake(session=session)

        batch_header = batch.generate_new_batch_header()
        batch_trailer = batch.generate_new_batch_trailer()

        with file_path.open(mode="w+") as f:
            f.write(batch_header.to_string())
            f.write("\n")

            for record in batch.iter_records():
                f.write(record.to_string())
                f.write("\n")

            f.write(batch_trailer.to_string())

    @provide_session
    def write_snowflake_table_from_csv_file(self, filename: str = None, session=None) -> None:

        batch = self.get_batch()
        batch.retrieve_records_from_file(filename)

        # todo; refactor to bulk sync
        # fine for now as its only reject files we are processing
        records = list(batch.iter_records())
        dt = self.file_meta.dt.date()

        for record in records:
            record.snapshot_date = dt

        session.add_all(records)
        session.commit()

    def exists_file_sftp(self) -> bool:
        return len(self.get_matching_files_sftp()) > 0

    def get_matching_files_sftp(self) -> List[str]:
        sftp_hook = get_sftp_hook_from_secret(secret_name=self.sftp_secret_name)
        file_name_regex = self.file_meta.file_name_regex
        files_sftp_dir = sftp_hook.list_dir(self.file_meta.sftp_file_directory)
        return [sftp_file for sftp_file in files_sftp_dir if re.search(file_name_regex, sftp_file)]

    def push_to_sftp(self, force: bool = False, filename: str = None) -> None:
        sftp_hook = get_sftp_hook_from_secret(secret_name=self.sftp_secret_name)

        file_path = filename or self.file_meta.file_name
        sftp_file_path = os.path.join(self.file_meta.sftp_file_directory, file_path)

        with sftp_hook.ssh_hook.get_conn().open_sftp() as sftp:
            try:
                sftp.stat(sftp_file_path)
            except IOError:
                if not force:
                    ValueError(f"the file: {sftp_file_path} already exists on sftp")
        logger.info(f"Loading file {file_path} to SFTP {sftp_file_path}")
        sftp_hook.copy(
            local_filepath=file_path,
            remote_filepath=sftp_file_path,
            create_intermediate_dirs=True,
            confirm=True,
        )

    def pull_from_sftp(self, filename: str = None) -> None:
        file_path_str = filename or self.file_meta.file_name
        file_path = Path(file_path_str)

        try:
            file_path.unlink()
        except FileNotFoundError:
            pass

        sftp_hook = get_sftp_hook_from_secret(secret_name=self.sftp_secret_name)

        sftp_hook.copy(
            operation=SFTPOperation.GET,
            local_filepath=file_path,
            remote_filepath=os.path.join(self.file_meta.sftp_file_directory, file_path),
            create_intermediate_dirs=False,
            confirm=True,
        )

    def push_to_s3(self, force: bool = False, filename: str = None) -> None:
        s3_hook = S3Hook()

        file_path = filename or self.file_meta.file_name
        s3_path = os.path.join(self.file_meta.sftp_file_directory, file_path)

        file_exists = s3_hook.check_for_key(key=s3_path, bucket_name=self.s3_backup_bucket_name)

        if file_exists and not force:
            raise ValueError(f"the file: {s3_path} already exists on s3")
        else:
            logger.info(f"Loading file {file_path} to S3 {self.s3_backup_bucket_name}/{s3_path}")
            s3_hook.load_file(
                filename=file_path,
                key=s3_path,
                bucket_name=self.s3_backup_bucket_name,
                replace=True,
            )

    def push(self, force: bool = False, filename: str = None) -> None:
        """
        meant to be idempotent and resumable
        behavior changes based on internal state
        """

        self.write_csv_file_from_snowflake(filename=filename)

        self.push_to_s3(force=force, filename=filename)
        self.push_to_sftp(force=force, filename=filename)

    def pull(self, force: bool = False) -> None:

        matched_files = self.get_matching_files_sftp()

        if len(matched_files) == 0:
            logger.info(f"No Files found for {self.file_meta.file_type}/{self.file_meta.dt}")
            return

        logger.info(
            f"Files for {self.file_meta.file_type}/{self.file_meta.dt}: " f"{str(matched_files)}"
        )

        for matched_file in matched_files:
            logger.info(f"Attempting to load file {str(matched_file)} to Snowflake")
            self.pull_from_sftp(filename=matched_file)
            self.push_to_s3(filename=matched_file, force=True)
            self.write_snowflake_table_from_csv_file(filename=matched_file)
