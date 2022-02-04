from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from hashlib import sha256

from python.neuraflash import queries
from python.neuraflash.pipedrive_api import (
    download_file_from_pipedrive,
    retrieve_file_metadata_from_pipedrive,
)
from python.neuraflash.utils import (
    FILE_TABLE_NAME,
    S3_BUCKET_NAME,
    S3_KEY_PREFIX_BY_ENVIRONMENT,
    get_sonder_snowflake_connection,
    resolve_full_table_name,
)


class PipedriveFile:
    def __init__(self, file_metadata: dict, file_bytes: bytes, environment: str):
        sha256_file_hash = sha256(file_bytes).hexdigest()
        self.file_metadata = file_metadata
        self.file_id = file_metadata["id"]
        self.file_bytes = file_bytes
        self.sha256_file_hash = sha256_file_hash
        self._db_file_record = None
        self.s3_key = f"{S3_KEY_PREFIX_BY_ENVIRONMENT[environment]}/files/{sha256_file_hash}"
        self.environment = environment

    @classmethod
    def create_from_file_info(cls, file_info: dict, environment: str) -> "PipedriveFile":
        file_id = file_info["id"]
        file_bytes = download_file_from_pipedrive(file_id)
        file_metadata = retrieve_file_metadata_from_pipedrive(file_id)
        return cls(file_metadata, file_bytes, environment)

    def download_file_from_pipedrive(self) -> bytes:
        file_bytes = download_file_from_pipedrive(file_id=self.file_id)
        return file_bytes

    @property
    def db_file_record(self):
        if not self._db_file_record:
            db_file_record = {
                "pipedrive_file_id": self.file_id,
                "deal_id": self.file_metadata["deal_id"],
                "user_id": self.file_metadata["user_id"],
                "person_id": self.file_metadata["person_id"],
                "name": self.file_metadata["name"],
                "file_name": self.file_metadata["file_name"],
                "s3_bucket": S3_BUCKET_NAME,
                "s3_key": self.s3_key,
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
        file_table_name = resolve_full_table_name(
            environment=self.environment, table=FILE_TABLE_NAME
        )
        params = {"table": file_table_name, **self.db_file_record}
        with get_sonder_snowflake_connection() as sonder_snowflake:
            sonder_snowflake.execute(queries.INSERT_FILE_INFO_INTO_FILE_TABLE_SQL, params)
