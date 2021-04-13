import shutil
from dengbase.aws.s3_hook import S3Hook
from pathlib import Path
from tempfile import NamedTemporaryFile

from python.onyx.batch import Batch
from python.onyx.constants import DELIMITER
from python.onyx.file_meta import FileMeta, RecordType
from python.onyx.utils import (
    get_s3_backup_bucket_name,
    get_sftp_secret_name,
    get_snowflake_secret_name,
)
from python.utils.hook_adapter import get_sftp_hook_from_secret, get_snowflake_hook_from_secret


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

    def prepare_local_batch_for_export(self, overwrite_header=False, overwrite_trailer=False):
        batch = self.get_batch()

        # this iterates through the file multiple timmes
        # should this be moved over to Batch class?

        # these are also used as flags to determine
        # whether headers and trailers need to be added
        file_header = None
        file_trailer = None

        if overwrite_header or not batch.file_has_header:
            file_header = batch.generate_new_batch_header()
        if overwrite_trailer or not batch.file_has_trailer:
            file_trailer = batch.generate_new_batch_trailer()

        batch_file_content_generator = batch.get_batch_file_content_generator()

        with NamedTemporaryFile(mode="w+", delete=False) as f:
            if file_header:
                f.write(file_header.to_string())
                f.write("\n")

            # we skip writing headers or trailers if we previously wrote them
            for record in batch_file_content_generator:
                _record = record.strip("\n")
                if _record.startswith("BH") and file_header is None:
                    f.write(_record)
                    f.write("\n")
                elif _record.startswith("BH") and file_header is not None:
                    pass
                elif _record.startswith("BT") and file_trailer is None:
                    f.write(_record)
                    f.write("\n")
                elif _record.startswith("BT") and file_trailer is not None:
                    pass
                elif _record.startswith("PP"):
                    # PP Record type is the only record type that
                    # does not end with a || as defined by onyx
                    f.write(_record)
                    f.write("\n")
                else:
                    f.write(f"{_record}||")
                    f.write("\n")

            if file_trailer:
                f.write(file_trailer.to_string())

        shutil.move(src=f.name, dst=self.file_meta.local_file_path)

    def write_record_type_from_snowflake(self, record_type: RecordType) -> None:
        snowflake_hook = get_snowflake_hook_from_secret(secret_name=self.snowflake_secret_name)

        query = record_type.retrival_query
        query_parameters = self.file_meta.get_retrival_sql_parameters()

        df = snowflake_hook.query_to_df(query=query, params=query_parameters)
        if len(df) > 0:
            df.to_csv(
                path_or_buf=self.file_meta.local_file_path,
                mode="a",
                na_rep="",  # as per interface specs,
                index=False,
                header=False,
                sep=DELIMITER,
            )
        else:
            raise ValueError(
                "The snowflake retrival query returned zero rows"
                f"for the record type {record_type.record_type}"
            )

    def write_csv_file_from_snowflake(self):
        # as pandas writes to the file in append mode, we remove the file if it exists
        # we explictly wrap this in a try block as the missing_ok parameter does not exist
        # https://bugs.python.org/issue33123
        try:
            Path(self.file_meta.local_file_path).unlink()
        except FileNotFoundError:
            pass

        for record_type in self.file_meta.file_type.RECORD_TYPES:
            self.write_record_type_from_snowflake(record_type=record_type)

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
        self.prepare_local_batch_for_export()

        self.push_to_s3(force=force)
        self.push_to_sftp(force=force)

    def pull(self, force: bool = False):
        raise NotImplementedError()
