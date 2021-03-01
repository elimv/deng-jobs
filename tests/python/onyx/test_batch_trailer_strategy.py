import pytest  # noqa

from python.onyx.batch import BatchTrailer, DefaultBatchTrailerStrategy
from python.onyx.exceptions import InvalidRecordException
from python.onyx.utils import FileReaderContainer


def test_if_line_is_valid_record_success():
    line = "BT|....."
    DefaultBatchTrailerStrategy.check_line_is_valid_record(record=line)


def test_if_line_is_valid_record_failure():
    line = "BADRECORD|....."
    with pytest.raises(InvalidRecordException):
        DefaultBatchTrailerStrategy.check_line_is_valid_record(record=line)


def test_get_batch_trailer_calculate(tmp_path, batch_contents_with_header_body_trailer):
    batch_file = tmp_path / "batch_file.txt"
    batch_file.write_text(batch_contents_with_header_body_trailer)

    file_content_generator = FileReaderContainer(file_path=batch_file)
    batch_trailer = DefaultBatchTrailerStrategy.get_batch_trailer(
        file_content_generator=file_content_generator
    )

    expected_batch_trailer = BatchTrailer(
        total_pr_records=1,
        total_pa_records=1,
        total_pp_records=1,
        total_revenue_amount_for_pr_records=15998,
        total_gross_commission_amount_for_pr_records=1599,
        total_adjustment_amount_for_pr_records=0,
        total_net_comission_due_amount_for_pr_records=15992,
    )

    assert batch_trailer == expected_batch_trailer
