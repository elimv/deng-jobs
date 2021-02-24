import pytest

from python.iadb import queries
from python.iadb.queries import registry


@pytest.fixture
def mocked_queries(monkeypatch):
    # Clear query registry for testing
    monkeypatch.setattr(registry, "QUERIES", {})

    @registry.register_query("sample query")
    def sample_query_getter(**configurations):
        return f"This is a sample query. Database: {configurations['database']}"


@pytest.mark.usefixtures("mocked_queries")
def test_get_query_returns_query_when_provided_with_valid_name(monkeypatch):
    test_database = "TestDatabase"
    monkeypatch.setenv("SNOWFLAKE_DATABASE", test_database)
    query_name = "sample query"

    query = queries.get_query(query_name)

    assert query == f"This is a sample query. Database: {test_database}"


@pytest.mark.usefixtures("mocked_queries")
def test_get_query_raises_exception_when_provided_with_unknown_name(monkeypatch):
    test_database = "TestDatabase"
    monkeypatch.setenv("SNOWFLAKE_DATABASE", test_database)

    invalid_query_name = "non-existant query"

    with pytest.raises(
        ValueError,
        match=f"No query registered with the name '{invalid_query_name}'!",
    ):
        _ = queries.get_query(invalid_query_name)
