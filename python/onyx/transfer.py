from dengbase.aws.s3_hook import S3Hook
from pathlib import Path

from dengbase.sftp_hook import SFTPOperation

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
    def write_csv_file_from_snowflake(self, session=None):
        # https://bugs.python.org/issue33123
        file_path = Path(self.file_meta.local_file_path)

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
    def write_snowflake_table_from_csv_file(self, session=None) -> None:

        batch = self.get_batch()
        batch.retrieve_records_from_file()

        # todo; refactor to bulk sync
        # fine for now as its only reject files we are processing
        records = list(batch.iter_records())
        dt = self.file_meta.dt.date()

        for record in records:
            record.snapshot_date = dt

        session.add_all(records)
        session.commit()

    def push_to_sftp(self, force: bool = False) -> None:
        sftp_hook = get_sftp_hook_from_secret(secret_name=self.sftp_secret_name)

        with sftp_hook.ssh_hook.get_conn().open_sftp() as sftp:
            try:
                sftp.stat(self.file_meta.sftp_file_path)
            except IOError:
                if not force:
                    ValueError(f"the file: {self.file_meta.sftp_file_path} already exists on sftp")

        sftp_hook.copy(
            local_filepath=self.file_meta.local_file_path,
            remote_filepath=self.file_meta.sftp_file_path,
            create_intermediate_dirs=True,
            confirm=True,
        )

    def pull_from_sftp(self) -> None:
        file_path = Path(self.file_meta.local_file_path)

        try:
            file_path.unlink()
        except FileNotFoundError:
            pass

        sftp_hook = get_sftp_hook_from_secret(secret_name=self.sftp_secret_name)

        sftp_hook.copy(
            operation=SFTPOperation.GET,
            local_filepath=self.file_meta.local_file_path,
            remote_filepath=self.file_meta.sftp_file_path,
            create_intermediate_dirs=False,
            confirm=True,
        )

    def push_to_s3(self, force: bool = False) -> None:
        s3_hook = S3Hook()

        file_exists = s3_hook.check_for_key(
            key=self.file_meta.sftp_file_path, bucket_name=self.s3_backup_bucket_name
        )

        if file_exists and not force:
            raise ValueError(f"the file: {self.file_meta.sftp_file_path} already exists on s3")
        else:
            s3_hook.load_file(
                filename=self.file_meta.local_file_path,
                key=self.file_meta.sftp_file_path,
                bucket_name=self.s3_backup_bucket_name,
                replace=True,
            )

    def push(self, force: bool = False) -> None:
        """
        meant to be idempotent and resumable
        behavior changes based on internal state
        """

        self.write_csv_file_from_snowflake()

        self.push_to_s3(force=force)
        self.push_to_sftp(force=force)

    def pull(self, force: bool = False) -> None:

        self.pull_from_sftp()
        self.push_to_s3(force=True)

        self.write_snowflake_table_from_csv_file()
