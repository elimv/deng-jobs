import os
from abc import ABC
from datetime import datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.sftp_hook import SFTPHook
from dengbase.sonder_snowflake import SonderSnowflake
from pathlib import Path
from tempfile import NamedTemporaryFile

from python.medallia.utils import (
    get_query_contents,
    get_query_path_by_name,
    get_s3_backup_bucket_name,
    get_sftp_airbnb_remote_host_path,
    get_sftp_airbnb_secret_name,
    get_sftp_guest_remote_host_path,
    get_sftp_guest_secret_name,
    get_sftp_sonder_remote_host_path,
    get_sftp_sonder_secret_name,
    get_sftp_star_rating_remote_host_path,
    get_sftp_star_rating_secret_name,
    get_snowflake_secret_name,
)
from python.utils.hook_adapter import get_sftp_hook_from_secret, get_snowflake_hook_from_secret


class FileTransferMeta(ABC):
    date_format = "%Y%m%d%H%M"
    file_type: str = NotImplemented  # type: ignore

    def __init__(self, dt: datetime):
        self.dt = dt

    def get_sftp_secret_name(self) -> str:
        # pluggable secret function
        raise NotImplementedError()

    def get_sftp_remote_host_path(self) -> str:
        raise NotImplementedError()

    @property
    def formatted_date(self) -> str:
        return self.dt.strftime(self.date_format)

    @property
    def file_name(self) -> str:
        return f"{self.file_type}_{self.formatted_date}.csv"

    @property
    def s3_backup_path(self) -> str:
        return f"medallia/{self.file_name}"

    @property
    def remote_file_name(self) -> str:
        remote_host_prefix = self.get_sftp_remote_host_path()
        remote_host_path = os.path.join(remote_host_prefix, self.file_name)
        return remote_host_path

    @property
    def resource_query_path(self) -> Path:
        return get_query_path_by_name(query_name=self.file_type)

    def get_retrieval_query(self) -> str:
        return get_query_contents(query_path=self.resource_query_path)

    @classmethod
    def from_file_type(cls, file_type: str, dt: datetime) -> "FileTransferMeta":
        if file_type == "guest":
            kls = GuestFileTransferMeta
        elif file_type == "airbnb":
            kls = AirbnbFileTransferMeta  # type: ignore
        elif file_type == "sonder":
            kls = SonderFileTransferMeta  # type: ignore
        elif file_type == "star_rating":
            kls = StarRatingFileTransferMeta  # type: ignore
        else:
            raise ValueError(f"{file_type} is not a supported file type")

        return kls(dt=dt)  # type: ignore


class GuestFileTransferMeta(FileTransferMeta):
    file_type = "guest"

    def get_sftp_secret_name(self) -> str:
        return get_sftp_guest_secret_name()

    def get_sftp_remote_host_path(self) -> str:
        return get_sftp_guest_remote_host_path()


class AirbnbFileTransferMeta(FileTransferMeta):
    file_type = "airbnb"

    def get_sftp_secret_name(self) -> str:
        return get_sftp_airbnb_secret_name()

    def get_sftp_remote_host_path(self) -> str:
        return get_sftp_airbnb_remote_host_path()


class SonderFileTransferMeta(FileTransferMeta):
    file_type = "sonder"

    def get_sftp_secret_name(self) -> str:
        return get_sftp_sonder_secret_name()

    def get_sftp_remote_host_path(self) -> str:
        return get_sftp_sonder_remote_host_path()


class StarRatingFileTransferMeta(FileTransferMeta):
    file_type = "star_rating"

    def get_sftp_secret_name(self) -> str:
        return get_sftp_star_rating_secret_name()

    def get_sftp_remote_host_path(self) -> str:
        return get_sftp_star_rating_remote_host_path()


class FileTransfer:
    def __init__(self, file_transfer_meta: FileTransferMeta):
        self.file_transfer_meta = file_transfer_meta

    @property
    def snowflake_secret_name(self):
        return get_snowflake_secret_name()

    @property
    def sftp_secret_name(self):
        return self.file_transfer_meta.get_sftp_secret_name()

    @property
    def s3_backup_bucket_name(self) -> str:
        return get_s3_backup_bucket_name()

    def get_snowflake_hook(self) -> SonderSnowflake:
        return get_snowflake_hook_from_secret(secret_name=self.snowflake_secret_name)

    def get_sftp_hook(self) -> SFTPHook:
        return get_sftp_hook_from_secret(secret_name=self.sftp_secret_name)

    def get_s3_hook(self) -> S3Hook:
        return S3Hook()

    def retrieve_from_snowflake(self, local_path: str):
        query = self.file_transfer_meta.get_retrieval_query()
        snowflake_hook = self.get_snowflake_hook()

        df = snowflake_hook.query_to_df(query=query)
        df.to_csv(path_or_buf=local_path, na_rep="NULL", index=False, header=True, sep=",")

    def push_to_s3(self, local_path: str) -> None:
        s3_hook = self.get_s3_hook()

        s3_hook.load_file(
            filename=local_path,
            key=self.file_transfer_meta.s3_backup_path,
            bucket_name=self.s3_backup_bucket_name,
            replace=True,
        )

    def push_to_sftp(self, local_path: str) -> None:
        sftp_hook = self.get_sftp_hook()

        sftp_hook.copy(
            local_filepath=local_path,
            remote_filepath=self.file_transfer_meta.remote_file_name,
            create_intermediate_dirs=True,
            confirm=True,
        )

    def push(self):
        with NamedTemporaryFile(mode="w+") as temp_file:
            self.retrieve_from_snowflake(local_path=temp_file.name)
            self.push_to_s3(local_path=temp_file.name)
            self.push_to_sftp(local_path=temp_file.name)

    def pull(self):
        raise NotImplementedError()
