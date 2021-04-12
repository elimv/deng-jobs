import os
from abc import ABC
from datetime import datetime
from typing import Any, Dict, List

from python.onyx.constants import ONYX_CODE, SONDER_HOTEL_CHAIN_CODE
from python.onyx.utils import get_sftp_path
from python.utils.get_file_path import get_relative_file_path


class RecordType:
    def __init__(self, record_type: str):
        self.record_type = record_type

    @property
    def retrival_query_path(self):
        hard_file_path = f"queries/{self.record_type}_retrival_query.sql"
        file_path = get_relative_file_path(file_path=hard_file_path, caller_file_path=__file__)
        return file_path

    @property
    def retrival_query(self):
        return self.retrival_query_path.read_text()


class FileType(ABC):
    FILE_TYPE: str = NotImplemented
    RECORD_TYPES: List[RecordType] = NotImplemented
    SEQUENCE_NUM: str = NotImplemented

    @classmethod
    def from_file_type(cls, file_type: str) -> "FileType":

        file_type = file_type.upper()

        if file_type == "PR":
            kls = PRFileType
        elif file_type == "PM":
            kls = PMFileType  # type: ignore
        else:
            raise ValueError("FileType not supported")
        return kls()


class PRFileType(FileType):
    FILE_TYPE = "PR"
    RECORD_TYPES = [RecordType("PR"), RecordType("PA"), RecordType("PP")]
    SEQUENCE_NUM = "001"


class PMFileType(FileType):
    FILE_TYPE = "PM"
    RECORD_TYPES = [RecordType("PM")]
    SEQUENCE_NUM = "002"


class FileMeta(ABC):
    internal_hotel_chain_code: str = NotImplemented
    external_hotel_chain_code: str = NotImplemented
    date_format = "%y%m%d%H%M"

    def __init__(self, dt: datetime, file_type: FileType):
        self.dt = dt
        self.file_type = file_type

    def get_retrival_sql_parameters(self) -> Dict[str, Any]:
        # TODO abstract this away into being config driven
        # would no longer require us to depeand on snowflake connection for scope
        # and allow for a wider range of variable options
        # currently staying here, might make sense to move to file types
        query_parameters = {
            "SNAPSHOT_DATE": self.dt.strftime("%Y-%m-%d"),
        }

        return query_parameters

    @property
    def formatted_date(self) -> str:
        return self.dt.strftime(self.date_format)

    @property
    def file_name(self) -> str:
        return f"{self.file_type.FILE_TYPE}{self.internal_hotel_chain_code}{self.formatted_date}.in"

    @property
    def local_file_path(self) -> str:
        return self.file_name

    @property
    def sftp_file_directory(self) -> str:
        return get_sftp_path()

    @property
    def sftp_file_path(self) -> str:
        return os.path.join(self.sftp_file_directory, self.file_name)

    @classmethod
    def infer_from_file_name(cls, file_name: str) -> "FileMeta":

        base_file_name = os.path.splitext(file_name)[0]  # strip out the extension

        file_type = base_file_name[:2]
        chain_code = base_file_name[2:-10]
        dt_string = base_file_name[-10:]
        dt = datetime.strptime(dt_string, cls.date_format)

        if chain_code == InboundFileMeta.internal_hotel_chain_code:
            kls = InboundFileMeta
        elif chain_code == OutboundFileMeta.internal_hotel_chain_code:
            kls = OutboundFileMeta  # type: ignore
        else:
            raise ValueError(f"Unrecognized Hotel Chain Code: {chain_code}")

        inferred_file_type = FileType.from_file_type(file_type=file_type)

        return kls(file_type=inferred_file_type, dt=dt)


class InboundFileMeta(FileMeta):
    internal_hotel_chain_code = SONDER_HOTEL_CHAIN_CODE
    external_hotel_chain_code = ONYX_CODE


class OutboundFileMeta(FileMeta):
    internal_hotel_chain_code = ONYX_CODE
    external_hotel_chain_code = SONDER_HOTEL_CHAIN_CODE
