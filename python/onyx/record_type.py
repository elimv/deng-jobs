from datetime import datetime
from sqlalchemy import Column, Date, Integer, String
from sqlalchemy.orm import declarative_base, declarative_mixin, declared_attr
from sqlalchemy.orm.session import Session
from typing import Any, List

from python.onyx.constants import DELIMITER, RECORD_END
from python.onyx.db import provide_session

Base = declarative_base()  # type: Any


@declarative_mixin
class RecordTypeMixin:
    RECORD_PREFIX: str = NotImplemented
    HAS_RECORD_END: bool = True
    HAS_RECORD_FINAL_DELIMITER = (
        False  # some records such as RJ/BH/BT/BS has a single delimiter at the end
    )
    NON_EXPORTABLE_COLUMN_NAMES: List[str] = ["snapshot_date"]

    @declared_attr
    def snapshot_date(cls):
        # we do it this way such that snapshot date
        # appears last when we list out columns
        return Column(Date)

    @declared_attr
    def __tablename__(cls):
        return cls.__name__.lower()

    @classmethod
    @provide_session
    def get_records_for_snapshot_date(
        cls, session: Session, snapshot_date: datetime
    ) -> List["RecordTypeMixin"]:
        query = session.query(cls).filter(cls.snapshot_date == snapshot_date.date())
        return query.all()

    @classmethod
    def get_columns(cls) -> List[str]:
        # we take advantage of the implicit insertion
        # column order from python dicts in 3.7
        return list(cls.__table__.c.keys())  # type: ignore

    @classmethod
    def get_exportable_columns(cls) -> List[str]:
        return [
            column for column in cls.get_columns() if column not in cls.NON_EXPORTABLE_COLUMN_NAMES
        ]

    @classmethod
    def from_string(cls, record_string: str, **kwargs) -> "RecordTypeMixin":

        if cls.HAS_RECORD_END and record_string.endswith(RECORD_END):
            # we remove the `||` representing the record end
            record_end_length = len(RECORD_END)
            record_string = record_string[:-record_end_length]
        elif cls.HAS_RECORD_END and not record_string.endswith(RECORD_END):
            raise ValueError("f{record_string} does not end with a || record end")

        if cls.HAS_RECORD_FINAL_DELIMITER and record_string.endswith(DELIMITER):
            record_end_length = len(DELIMITER)
            record_string = record_string[:-record_end_length]
        elif cls.HAS_RECORD_FINAL_DELIMITER and not record_string.endswith(DELIMITER):
            raise ValueError("f{record_string} does not end with a delimiter")

        record_string_tuple = record_string.split(DELIMITER)

        # replace all '' to None
        cls_arguments = [None if item == "" else item for item in record_string_tuple]

        # check if record type matches
        if cls_arguments[0] != cls.RECORD_PREFIX:
            raise ValueError(f"The record type {cls.__name__} must start with {cls.RECORD_PREFIX}")
        # check for column length

        if len(cls_arguments) != len(cls.get_exportable_columns()):
            raise ValueError(
                f"The record type {cls.__name__} requires "
                f"{len(cls.get_exportable_columns())} arguments, "
                f"{len(cls_arguments)} was provided"
            )

        cls_kwargs = {k: v for k, v in zip(cls.get_exportable_columns(), cls_arguments)}
        cls_kwargs.update(kwargs)

        return cls(**cls_kwargs)  # type: ignore

    def to_string(self) -> str:
        # get corresponding value for each column
        list_representation = [getattr(self, column) for column in self.get_exportable_columns()]
        # convert each column to a string representation
        list_representation = [
            "" if column is None else str(column) for column in list_representation
        ]
        string_representation = DELIMITER.join(list_representation)

        if self.HAS_RECORD_END:
            string_representation += RECORD_END
        if self.HAS_RECORD_FINAL_DELIMITER:
            string_representation += DELIMITER

        return string_representation

    def increment_batch_trailer(self, batch_trailer):
        raise NotImplementedError()


class PaymentRecordRecordType(RecordTypeMixin, Base):
    RECORD_PREFIX = "PR"

    __tablename__ = "PR_PAYMENT_RECORD_SNAPSHOTS"
    __table_args__ = {"schema": "ONYX_SNAPSHOTS"}

    record_type = Column(String)
    payment_record_type = Column(String)
    action_code = Column(String)
    payment_record_number = Column(String, primary_key=True)
    brand_code = Column(String)
    property_id = Column(String)
    booking_source = Column(String)
    primary_confirmation_number = Column(String)
    secondary_confirmation_number = Column(String)
    cancellation_number = Column(String)
    cancellation_origination_code = Column(String)
    corporate_id_number = Column(String)
    agency_id = Column(String)
    guest_last_name = Column(String)
    guest_first_name = Column(String)
    pnr_number = Column(String)
    gnr_number = Column(String)
    gnr_sequence = Column(String)
    record_status_code = Column(String)
    record_reason_code = Column(String)
    arrival_date = Column(String)
    departure_date = Column(String)
    booking_date = Column(String)
    room_type = Column(String)
    number_of_nights = Column(Integer)
    number_of_rooms = Column(Integer)
    total_revenue = Column(String)
    gross_commission_due = Column(String)
    adjustment_amount = Column(String)
    net_commission_due = Column(String)
    commission_percentage = Column(String)
    commission_flat_amount = Column(String)
    transaction_currency_code = Column(String)
    total_tax_records = Column(String)
    total_tax_amount = Column(String)
    rate_plan_code = Column(String)
    promotion_code = Column(String)

    def increment_batch_trailer(self, batch_trailer):
        batch_trailer.total_pr_records += 1

        batch_trailer.total_revenue_amount_for_pr_records += int(self.total_revenue)
        batch_trailer.total_gross_commission_amount_for_pr_records += int(self.gross_commission_due)
        batch_trailer.total_adjustment_amount_for_pr_records += int(self.adjustment_amount)
        batch_trailer.total_net_comission_due_amount_for_pr_records += int(self.net_commission_due)

        return batch_trailer


class AgencyInformationRecordType(RecordTypeMixin, Base):
    RECORD_PREFIX = "PA"

    __tablename__ = "PA_AGENCY_INFORMATION"
    __table_args__ = {"schema": "ONYX"}

    record_type = Column(String)
    payment_record_number = Column(String, primary_key=True)
    brand_code = Column(String)
    agency_name = Column(String)
    agency_address_1 = Column(String)
    agency_address_2 = Column(String)
    agency_address_3 = Column(String)
    agency_city = Column(String)
    agency_state_code = Column(String)
    agency_country_code = Column(String)
    agency_postal_code = Column(String)
    agency_phone_number = Column(String)
    agency_payment_currency = Column(String)

    def increment_batch_trailer(self, batch_trailer):
        batch_trailer.total_pa_records += 1
        return batch_trailer


class PropertyMaintenanceRecordType(RecordTypeMixin, Base):
    RECORD_PREFIX = "PM"

    __tablename__ = "PM_PROPERTY_MAINTENANCE_SNAPSHOTS"
    __table_args__ = {"schema": "ONYX_SNAPSHOTS"}

    record_type = Column(String)
    brand_code = Column(String)
    property_id = Column(String, primary_key=True)
    action_code = Column(String)
    property_name = Column(String)
    address_line_1 = Column(String)
    address_line_2 = Column(String)
    city_name = Column(String)
    state_code = Column(String)
    country_code = Column(String)
    postal_code = Column(String)
    telephone_number = Column(String)
    hotel_tax_id = Column(String)
    fax_number = Column(String)
    property_funding_currency = Column(String)
    property_invoice_currency = Column(String)
    email_address = Column(String)
    invoice_delivery_method = Column(String)
    direct_debit = Column(String)
    location_id = Column(String)
    effective_start_date = Column(Date)
    effective_termination_date = Column(Date)
    property_license_number = Column(String)
    sub_brand = Column(String)
    entity_number = Column(String)
    site_sequence_number = Column(String)
    exception_start_date = Column(Date)
    exception_end_date = Column(Date)
    vat_invoice_flag = Column(String)
    funding_flag = Column(String)

    def increment_batch_trailer(self, batch_trailer):
        batch_trailer.total_pm_records += 1
        return batch_trailer


class PaymentProcessingRecordType(RecordTypeMixin, Base):
    RECORD_PREFIX = "PP"
    HAS_RECORD_END = False

    __tablename__ = "PP_PAYMENT_PROCESSING"
    __table_args__ = {"schema": "ONYX"}

    record_type = Column(String)
    payment_record_number = Column(String, primary_key=True)
    brand_code = Column(String)
    report_id = Column(String)
    surrogate_number = Column(String)
    parent_child_indicator = Column(String)
    affiliation_of_ta = Column(String)
    primary_source_code = Column(String)
    secondary_source_code = Column(String)
    invoice_flag = Column(String)
    commission_processing_flag = Column(String)
    grouping_id = Column(String)
    thirdparty_fee_invoice_code = Column(String)
    thirdparty_fee_invoice_amount = Column(String)
    category_id = Column(String)

    def increment_batch_trailer(self, batch_trailer):
        batch_trailer.total_pp_records += 1
        return batch_trailer


class RejectRecordType(RecordTypeMixin, Base):
    RECORD_PREFIX = "RJ"
    HAS_RECORD_END = True
    HAS_RECORD_FINAL_DELIMITER = False

    __tablename__ = "RJ_REJECTS"
    __table_args__ = {"schema": "ONYX"}

    record_type = Column(String(2))
    brand_code = Column(String(2))
    payment_record_number = Column(String(12), primary_key=True)
    property_id = Column(String(10))
    record_type_flag = Column(String(2))
    error_code = Column(String(16))
    snapshot_date = Column(Date, primary_key=True)


class DetailedPaymentRecordType(RecordTypeMixin, Base):
    RECORD_PREFIX = "DP"
    HAS_RECORD_END = False
    HAS_RECORD_FINAL_DELIMITER = True

    __tablename__ = "DETAILED_PAYMENT_RECORDS"
    __table_args__ = {"schema": "ONYX"}

    record_type = Column(String)
    payment_record_number = Column(String, primary_key=True)
    brand_code = Column(String)
    property_id = Column(String)
    period_ending_date = Column(String, primary_key=True)
    confirmation_number = Column(String)
    record_status_code = Column(String)
    arrival_date = Column(String)
    departure_date = Column(String)
    net_due = Column(String)
    paid_commission_amount = Column(String)
    transaction_currency_code = Column(String)
    payment_currency_code = Column(String)
    method_of_payment = Column(String)
    date_of_payment = Column(String)
    total_payment_amount = Column(String)
    usd_total_payment_amount = Column(String)
    payment_id = Column(String)
    bank_routing_number = Column(String)
    onyx_statement_number = Column(String)
    booking_source = Column(String)
    pr_type = Column(String)
    total_revenue_usd = Column(String)
    total_revenue_local_currency = Column(String)
    total_tax_usd = Column(String)
    total_tax_local = Column(String)
    surrogate_number = Column(String)
    snapshot_date = Column(Date, primary_key=True)
