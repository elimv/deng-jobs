import os
from abc import ABC
from datetime import datetime
from typing import List

from python.onyx.constants import ONYX_CODE, SONDER_HOTEL_CHAIN_CODE
from python.onyx.record_type import (
    AgencyInformationRecordType,
    PaymentProcessingRecordType,
    PaymentRecordRecordType,
    PropertyMaintenanceRecordType,
    RecordTypeMixin,
)
from python.onyx.utils import get_sftp_inbound_path, get_sftp_outbound_path


class FileType(ABC):
    FILE_TYPE: str = NotImplemented
    RECORD_TYPES: List[RecordTypeMixin] = NotImplemented
    SEQUENCE_NUM: str = (
        NotImplemented  # we use this so we don't have to keep track of past files sent
    )

    def __init__(self):
        self._record_types = {}

        for record_type in self.RECORD_TYPES:
            self._record_types[record_type.RECORD_PREFIX] = record_type

    @classmethod
    def from_file_type(cls, file_type: str) -> "FileType":

        file_type = file_type.upper()

        if file_type == "PR":
            kls = PRFileType
        elif file_type == "PM":
            kls = PMFileType  # type: ignore
        elif file_type == "RJ":
            kls = RejectFileType  # type: ignore
        else:
            raise ValueError("FileType not supported")
        return kls()


class PRFileType(FileType):
    FILE_TYPE = "PR"
    SEQUENCE_NUM = "001"
    RECORD_TYPES = [
        AgencyInformationRecordType,  # type: ignore
        PaymentProcessingRecordType,  # type: ignore
        PaymentRecordRecordType,  # type: ignore
    ]


class PMFileType(FileType):
    FILE_TYPE = "PM"
    RECORD_TYPES = [PropertyMaintenanceRecordType]  # type: ignore
    SEQUENCE_NUM = "002"


class RejectFileType(FileType):
    FILE_TYPE = "SOJ"
    SEQUENCE_NUM = "003"


class FileMeta(ABC):
    internal_hotel_chain_code: str = NotImplemented
    external_hotel_chain_code: str = NotImplemented
    date_format = "%y%m%d%H%M"

    def __init__(self, dt: datetime, file_type: FileType):
        self.dt = dt
        self.file_type = file_type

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
        return get_sftp_inbound_path()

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

    @property
    def sftp_file_directory(self) -> str:
        return get_sftp_inbound_path()


class OutboundFileMeta(FileMeta):
    internal_hotel_chain_code = ONYX_CODE
    external_hotel_chain_code = SONDER_HOTEL_CHAIN_CODE

    @property
    def sftp_file_directory(self) -> str:
        return get_sftp_outbound_path()
