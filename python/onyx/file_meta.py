from abc import ABC
from datetime import datetime
from typing import List

from python.onyx.constants import ONYX_CODE, SONDER_HOTEL_CHAIN_CODE
from python.onyx.record_type import (
    AgencyInformationRecordType,
    DetailedPaymentRecordType,
    PaymentProcessingRecordType,
    PaymentRecordRecordType,
    PropertyMaintenanceRecordType,
    RecordTypeMixin,
    RejectRecordType,
)
from python.onyx.utils import NoDefinedFileName, get_sftp_inbound_path, get_sftp_outbound_path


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
        elif file_type == "DP":
            kls = DetailedPaymentFileType  # type: ignore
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
    FILE_TYPE = "RJSO"
    RECORD_TYPES = [RejectRecordType]  # type: ignore


class DetailedPaymentFileType(FileType):
    FILE_TYPE = "SOC"
    RECORD_TYPES = [DetailedPaymentRecordType]  # type: ignore


class FileMeta(ABC):
    internal_hotel_chain_code: str = NotImplemented
    external_hotel_chain_code: str = NotImplemented
    date_format = "%y%m%d%H%M"
    file_extension = "in"
    is_matched_using_regex = False

    def __init__(self, dt: datetime, file_type: FileType):
        self.dt = dt
        self.file_type = file_type

    @property
    def formatted_date(self) -> str:
        return self.dt.strftime(self.date_format)

    @property
    def file_name(self) -> str:
        if not self.is_matched_using_regex:
            return (
                f"{self.file_type.FILE_TYPE}{self.internal_hotel_chain_code}"
                f"{self.formatted_date}.{self.file_extension}"
            )
        else:
            raise NoDefinedFileName(
                f"No Filename for {self.file_type}. Use file_name_regex to match"
            )

    @property
    def file_name_regex(self) -> str:
        raise NotImplementedError

    @property
    def sftp_file_directory(self) -> str:
        raise NotImplementedError


class InboundFileMeta(FileMeta):
    internal_hotel_chain_code = SONDER_HOTEL_CHAIN_CODE
    external_hotel_chain_code = ONYX_CODE
    file_extension = "in"
    is_matched_using_regex = False

    @property
    def sftp_file_directory(self) -> str:
        return get_sftp_inbound_path()


class OutboundFileMeta(FileMeta):
    internal_hotel_chain_code = ONYX_CODE
    external_hotel_chain_code = SONDER_HOTEL_CHAIN_CODE
    file_extension = "out"
    date_format = "%Y%m%d"
    is_matched_using_regex = True

    @property
    def sftp_file_directory(self) -> str:
        return get_sftp_outbound_path()

    @property
    def file_name_regex(self) -> str:
        return f"^{self.file_type.FILE_TYPE}{self.formatted_date}[0-9]*.{self.file_extension}$"
