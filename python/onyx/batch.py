from dataclasses import dataclass

from datetime import datetime
from dengbase.logger import logger
from enum import Enum
from typing import DefaultDict, Dict, List

from python.onyx.constants import DELIMITER
from python.onyx.db import provide_session
from python.onyx.exceptions import InvalidTrailerException
from python.onyx.file_meta import FileMeta
from python.onyx.record_type import RecordTypeMixin
from python.onyx.utils import FileReaderContainer


class BatchHeaderArgument(Enum):
    record_id = 0
    origination_id = 1
    destination_id = 2
    batch_id = 3
    batch_creation_date = 4
    file_creation_time = 5
    version_number = 6


@dataclass
class BatchHeader:
    # eventually might want to refactor to use either pydantic or marshmallow
    # in order to strictly enforce validation of types and formatting
    # can we use enum to
    batch_id: str
    batch_creation_date: str
    file_creation_time: str
    origination_id: str
    destination_id: str
    version_number: str = "9.5"
    record_id: str = "BH"

    def to_string(self):
        # python keeps track of the order of dictionary additions
        batch_header_text = ""

        for batch_header_arg in BatchHeaderArgument:
            batch_header_value = getattr(self, batch_header_arg.name)
            batch_header_text += f"{batch_header_value}|"

        return batch_header_text

    @classmethod
    def from_string(cls, header_string: str) -> "BatchHeader":
        header_string = header_string.strip(DELIMITER)
        header_args = header_string.split("|")

        header_args_dict = {}

        for batch_header_arg in BatchHeaderArgument:
            header_args_dict[batch_header_arg.name] = header_args[batch_header_arg.value]

        return cls(**header_args_dict)


class BatchTrailerArgument(Enum):
    record_type = 0
    total_pr_records = 1
    total_pm_records = 2
    total_sc_records = 3
    total_sm_records = 4
    total_am_records = 5
    total_is_records = 6
    total_bs_records = 7
    total_rj_records = 8
    total_ms_records = 9
    total_mc_records = 10
    total_ns_records = 11
    total_cs_records = 12
    total_ps_records = 13
    total_dp_records = 14
    total_di_records = 15
    total_ir_records = 16
    total_rr_records = 17
    total_revenue_amount_for_pr_records = 18
    total_gross_commission_amount_for_pr_records = 19
    total_adjustment_amount_for_pr_records = 20
    total_net_comission_due_amount_for_pr_records = 21
    total_tx_records = 22
    total_tax_amount = 23
    total_pa_records = 24
    total_pp_records = 25
    total_ai_records = 26
    total_en_records = 27
    total_mi_records = 28


@dataclass
class BatchTrailer:
    # eventually might want to refactor to use either pydantic or marshmallow
    record_type: str = "BT"
    total_pr_records: int = 0
    total_pm_records: int = 0
    total_sc_records: int = 0
    total_sm_records: int = 0
    total_am_records: int = 0
    total_is_records: int = 0
    total_bs_records: int = 0
    total_rj_records: int = 0
    total_ms_records: int = 0
    total_mc_records: int = 0
    total_ns_records: int = 0
    total_cs_records: int = 0
    total_ps_records: int = 0
    total_dp_records: int = 0
    total_di_records: int = 0
    total_ir_records: int = 0
    total_rr_records: int = 0
    total_revenue_amount_for_pr_records: int = 0
    total_gross_commission_amount_for_pr_records: int = 0
    total_adjustment_amount_for_pr_records: int = 0
    total_net_comission_due_amount_for_pr_records: int = 0
    total_tx_records: int = 0
    total_tax_amount: int = 0
    total_pa_records: int = 0
    total_pp_records: int = 0
    total_ai_records: int = 0
    total_en_records: int = 0
    total_mi_records: int = 0

    def to_string(self):
        batch_trailer_text = ""

        for batch_trailer_arg in BatchTrailerArgument:
            batch_trailer_value = getattr(self, batch_trailer_arg.name)
            batch_trailer_text += f"{batch_trailer_value}|"

        return batch_trailer_text

    @classmethod
    def from_string(cls, trailer_string: str) -> "BatchTrailer":
        trailer_string = trailer_string.rstrip(DELIMITER)
        trailer_args = trailer_string.split(DELIMITER)

        # get type annotations for casting
        annotations = cls.__annotations__

        if len(annotations) != len(trailer_args):
            raise InvalidTrailerException("trailer argument length does not match length of inputs")

        trailer_arg_dict = {}

        for batch_trailer_arg in BatchTrailerArgument:
            kls = annotations[batch_trailer_arg.name]
            value = trailer_args[batch_trailer_arg.value]

            # cast the argument if its not of type str
            if kls != str:
                value = kls(value)

            trailer_arg_dict[batch_trailer_arg.name] = value

        return cls(**trailer_arg_dict)  # type: ignore


class Batch:
    def __init__(
        self,
        file_meta: FileMeta,
    ):
        self.file_meta = file_meta
        self.records: Dict[str, List[RecordTypeMixin]] = {}

    def generate_new_batch_header(self) -> BatchHeader:
        now = datetime.now()
        batch_creation_date = now.strftime("%Y%m%d")
        file_creation_time = now.strftime("%H%M")

        # currently we assume we only send one batch per day
        # we also assume that the batch date can be different from the date in the file name
        batch_datetime = self.file_meta.dt.strftime("%y%m%d")
        batch_sequence = self.file_meta.file_type.SEQUENCE_NUM
        batch_id = f"{batch_datetime}{batch_sequence}"

        batch_header = BatchHeader(
            batch_id=batch_id,
            batch_creation_date=batch_creation_date,
            file_creation_time=file_creation_time,
            origination_id=self.file_meta.internal_hotel_chain_code,
            destination_id=self.file_meta.external_hotel_chain_code,
        )

        return batch_header

    def iter_records(self):
        for record_type in self.records.values():
            for record in record_type:
                yield record

    @provide_session
    def retrieve_records_from_snowflake(self, session=None):
        for record_type in self.file_meta.file_type.RECORD_TYPES:
            records = record_type.get_records_for_snapshot_date(
                session=session, snapshot_date=self.file_meta.dt
            )

            self.records[record_type.RECORD_PREFIX] = records

    def retrieve_records_from_file(self, filename: str = None):
        batch_file_generator = self.get_batch_file_content_generator(filename)

        _records = DefaultDict(list)

        for record in batch_file_generator:
            record_prefix = record[:2]

            try:
                record_type = self.file_meta.file_type._record_types[record_prefix]
            except KeyError:
                logger.info(f"Ignoring record={record} because of an invalid record_type")
            else:
                _record = record.strip("\n")
                _record = record_type.from_string(_record)
                _records[record_prefix].append(_record)

        self.records = _records

    def generate_new_batch_trailer(self) -> BatchTrailer:

        batch_trailer = BatchTrailer()

        for _, records in self.records.items():
            for record in records:
                record.increment_batch_trailer(batch_trailer=batch_trailer)

        return batch_trailer

    def get_batch_file_content_generator(self, filename: str = None) -> FileReaderContainer:
        filepath = filename or self.file_meta.file_name
        return FileReaderContainer(file_path=filepath)
