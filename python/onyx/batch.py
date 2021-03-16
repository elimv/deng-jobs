from dataclasses import dataclass

from datetime import datetime
from enum import Enum

from python.onyx.constants import DELIMITER
from python.onyx.exceptions import InvalidRecordException, InvalidTrailerException
from python.onyx.file_meta import FileMeta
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


class DefaultBatchTrailerStrategy:
    @staticmethod
    def check_line_is_valid_record(record: str) -> None:
        # currently only a rudimentary check is implemented
        # we might want more complex validation in the future
        code_with_delimiter = record[:3]
        code = code_with_delimiter[:2]

        if not code.isupper():
            raise InvalidRecordException(
                f"'{record}' is an invalid record, all codes must be uppercase"
            )
        if not code_with_delimiter.endswith(DELIMITER):
            raise InvalidRecordException(
                f"'{record}'' is an invalid record, all records must end with {DELIMITER}"
            )

    @staticmethod
    def get_batch_trailer(file_content_generator: FileReaderContainer) -> BatchTrailer:

        batch_trailer = BatchTrailer()

        for record in file_content_generator:
            _record = record.strip("\n")

            if _record.endswith("||"):
                _record = _record[:-2]

            try:
                DefaultBatchTrailerStrategy.check_line_is_valid_record(record=_record)
            except InvalidRecordException as e:
                raise e
            else:
                code = _record[:2]

                if code in ("BH", "BT"):  # ignore if header or trailer
                    pass
                else:
                    # TODO better way to do this
                    attr_name = f"total_{code.lower()}_records"
                    setattr(
                        batch_trailer,
                        attr_name,
                        getattr(batch_trailer, attr_name) + 1,
                    )

                # special cases are handled here
                # what each item in the resulting tuple corresponds to
                # is hardcoded for now, in the future we can create object models
                # for each record type

                if code == "PR":
                    record_contents = DefaultBatchTrailerStrategy.split_record(record=_record)
                    batch_trailer.total_revenue_amount_for_pr_records += int(record_contents[26])
                    batch_trailer.total_gross_commission_amount_for_pr_records += int(
                        record_contents[27]
                    )
                    batch_trailer.total_adjustment_amount_for_pr_records = int(record_contents[28])
                    batch_trailer.total_net_comission_due_amount_for_pr_records = int(
                        record_contents[29]
                    )

                elif code == "TX":
                    record_contents = DefaultBatchTrailerStrategy.split_record(record=_record)
                    batch_trailer.total_tax_amount += int(record_contents[7])

        return batch_trailer

    @staticmethod
    def split_record(record: str):
        while record.endswith(DELIMITER):
            record = record[:-1]
        return record.split(DELIMITER)


class Batch:
    def __init__(
        self,
        file_meta: FileMeta,
    ):
        self.file_meta = file_meta

    def generate_new_batch_header(self) -> BatchHeader:
        now = datetime.now()
        batch_creation_date = now.strftime("%Y%m%d")
        file_creation_time = now.strftime("%H%M")

        # currently we assume we only send one batch per day
        # and hardcode the batch sequence
        # we also assume that the batch date can be different from the date in the file name
        batch_datetime = self.file_meta.dt.strftime("%y%m%d")
        batch_sequence = "001"
        batch_id = f"{batch_datetime}{batch_sequence}"

        batch_header = BatchHeader(
            batch_id=batch_id,
            batch_creation_date=batch_creation_date,
            file_creation_time=file_creation_time,
            origination_id=self.file_meta.internal_hotel_chain_code,
            destination_id=self.file_meta.external_hotel_chain_code,
        )

        return batch_header

    def generate_new_batch_trailer(self) -> BatchTrailer:
        # in the future batch trailer strategy might be pluggable
        batch_trailer_strategy = DefaultBatchTrailerStrategy
        file_content_generator = self.get_batch_file_content_generator()

        batch_trailer = batch_trailer_strategy.get_batch_trailer(
            file_content_generator=file_content_generator
        )
        return batch_trailer

    def get_batch_file_content_generator(self) -> FileReaderContainer:
        return FileReaderContainer(file_path=self.file_meta.local_file_path)

    def get_batch_file_first_line(self):
        file_content_generator = iter(self.get_batch_file_content_generator())
        first_line = next(file_content_generator)
        return first_line

    def get_batch_file_last_line(self):
        file_content_generator = self.get_batch_file_content_generator()
        for line in file_content_generator:
            last_line = line

        return last_line

    @property
    def file_has_header(self) -> bool:
        first_line = self.get_batch_file_first_line()
        return first_line.startswith("BH")

    @property
    def file_has_trailer(self):
        last_line = self.get_batch_file_last_line()
        return last_line.startswith("BT")
