import pytest  # noqa
from pathlib import Path

from python.onyx.file_meta import FileMeta


def test_inbound_file_name(inbound_file_meta):
    assert inbound_file_meta.file_name == "PRSD1102030405.in"
    assert inbound_file_meta.local_file_name == "PRSD1102030405.in"
    assert inbound_file_meta.remote_file_name == "onyx/PRSD1102030405.in"


def test_outbound_file_name(outbound_file_meta):
    assert outbound_file_meta.file_name == "PRHCC1102030405.in"
    assert outbound_file_meta.local_file_name == "PRHCC1102030405.in"
    assert outbound_file_meta.remote_file_name == "onyx/PRHCC1102030405.in"


def test_infer_from_file_name_outbound(outbound_file_meta):
    file_name = "PRHCC1102030405.in"
    inferred_file_meta = FileMeta.infer_from_file_name(file_name=file_name)

    assert inferred_file_meta.local_file_name == outbound_file_meta.local_file_name
    assert inferred_file_meta.remote_file_name == outbound_file_meta.remote_file_name
    assert inferred_file_meta.dt == outbound_file_meta.dt
    assert inferred_file_meta.file_type == "PR"


def test_infer_from_file_name_inbound(inbound_file_meta):
    file_name = "PRSD1102030405.in"
    inferred_file_meta = FileMeta.infer_from_file_name(file_name=file_name)

    assert inferred_file_meta.local_file_name == inbound_file_meta.local_file_name
    assert inferred_file_meta.remote_file_name == inbound_file_meta.remote_file_name
    assert inferred_file_meta.dt == inbound_file_meta.dt
    assert inferred_file_meta.file_type == "PR"


def test_retrival_query_path(inbound_file_meta):
    expected_path = Path("python/onyx/queries/PR_retrival_query.sql")
    assert inbound_file_meta.retrival_query_path.resolve() == expected_path.resolve()
