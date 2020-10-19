import pytest

from python.iadb import queries


@pytest.fixture(autouse=True)
def configure_environment(monkeypatch):
    monkeypatch.setattr(queries, "ENVIRONMENT_TO_DATABASE", {"test": "TestDatabase"})
    monkeypatch.setenv("CONFIG_ENV", "test")


@pytest.fixture
def mocked_queries(monkeypatch):
    # Clear query registry for testing
    monkeypatch.setattr(queries, "QUERIES", {})

    @queries.register_query("sample query")
    def sample_query_getter(**configurations):
        return f"This is a sample query. Database: {configurations['database']}"


@pytest.mark.usefixtures("mocked_queries")
def test_get_query_returns_query_when_provided_with_valid_name():
    query_name = "sample query"

    query = queries.get_query(query_name)

    assert query == "This is a sample query. Database: TestDatabase"


@pytest.mark.usefixtures("mocked_queries")
def test_get_query_raises_exception_when_provided_with_unknown_name():
    invalid_query_name = "non-existant query"

    with pytest.raises(
        ValueError,
        match=f"No query registered with the name '{invalid_query_name}'!",
    ):
        _ = queries.get_query(invalid_query_name)
