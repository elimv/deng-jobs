import pytest

from python.onyx.batch import BatchTrailer


@pytest.fixture
def batch_trailer():
    return BatchTrailer(
        record_type="BT",
        total_pr_records=1,
        total_pm_records=2,
        total_sc_records=3,
        total_sm_records=4,
        total_am_records=5,
        total_is_records=6,
        total_bs_records=7,
        total_rj_records=8,
        total_ms_records=9,
        total_mc_records=10,
        total_ns_records=11,
        total_cs_records=12,
        total_ps_records=13,
        total_dp_records=14,
        total_di_records=15,
        total_ir_records=16,
        total_rr_records=17,
        total_revenue_amount_for_pr_records=18,
        total_gross_commission_amount_for_pr_records=19,
        total_adjustment_amount_for_pr_records=20,
        total_net_comission_due_amount_for_pr_records=21,
        total_tx_records=22,
        total_tax_amount=23,
        total_pa_records=24,
        total_pp_records=25,
        total_ai_records=26,
        total_en_records=27,
        total_mi_records=28,
    )


@pytest.fixture
def batch_trailer_text():
    trailer_text = "BT|1|2|3|4|5|6|7|8|9|10|11|12|13|14|15|16|17|18|19|20|21|22|23|24|25|26|27|28|"
    return trailer_text


def test_get_batch_trailer(batch_trailer, batch_trailer_text):
    assert batch_trailer.get_batch_trailer() == batch_trailer_text


def test_get_batch_trailer_from_raw_text(batch_trailer, batch_trailer_text):
    assert BatchTrailer.from_raw_text(trailer_string=batch_trailer_text) == batch_trailer
