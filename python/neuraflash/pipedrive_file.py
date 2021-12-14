from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from hashlib import sha256

from python.neuraflash import queries
from python.neuraflash.pipedrive_api import download_file_from_pipedrive
from python.neuraflash.utils import (
    FILE_TABLE_NAME,
    S3_BUCKET_NAME,
    S3_KEY_PREFIX_BY_ENVIRONMENT,
    get_sonder_snowflake_connection,
    resolve_full_table_name,
)


class PipedriveFile:
    def __init__(self, file_info: dict, environment: str):
        self.file_info = file_info
        self.file_id = file_info["id"]
        self._file_bytes = None
        self._sha256_file_hash = None
        self._db_file_record = None
        self._s3_key = None
        self.environment = environment

    @property
    def sha256_file_hash(self):
        if not self._sha256_file_hash:
            sha256_file_hash = sha256(self.file_bytes).hexdigest()
            self._sha256_file_hash = sha256_file_hash
        return self._sha256_file_hash

    @property
    def file_bytes(self):
        if not self._file_bytes:
            self.download_file_from_pipedrive()
        return self._file_bytes

    def download_file_from_pipedrive(self) -> None:
        try:
            file_bytes = download_file_from_pipedrive(file_id=self.file_id)
        except Exception as e:
            logger.error(f"Error downloading file id {self.file_info['id']}: {e}")
            raise e

        self._file_bytes = file_bytes

    @property
    def s3_key(self):
        if not self._s3_key:
            s3_key = (
                f"{S3_KEY_PREFIX_BY_ENVIRONMENT[self.environment]}/files/{self.sha256_file_hash}"
            )
        self._s3_key = s3_key
        return self._s3_key

    @property
    def db_file_record(self):
        if not self._db_file_record:
            db_file_record = {
                "pipedrive_file_id": self.file_id,
                "deal_id": self.file_info["deal_id"],
                "person_id": self.file_info["person_id"],
                "name": self.file_info["name"],
                "file_name": self.file_info["file_name"],
                "s3_key": self.s3_key,
                "s3_bucket": S3_BUCKET_NAME,
                "file_hash": self.sha256_file_hash,
            }
            self._db_file_record = db_file_record
        return self._db_file_record

    def load_file_to_sonder_s3(self):
        s3_hook = S3Hook()
        s3_key = self.db_file_record["s3_key"]
        try:
            s3_hook.load_bytes(self.file_bytes, key=s3_key, bucket_name=S3_BUCKET_NAME)
        except ValueError:
            logger.warn("File with that hash already exists in S3")

    def record_downloaded_file_to_db(self):
        sonder_snowflake, _ = get_sonder_snowflake_connection()
        file_table_name = resolve_full_table_name(
            environment=self.environment, table=FILE_TABLE_NAME
        )
        params = {"table": file_table_name, **self.db_file_record}
        sonder_snowflake.execute(queries.INSERT_FILE_INFO_INTO_FILE_TABLE_SQL, params)
        sonder_snowflake.close()
